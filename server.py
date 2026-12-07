"""
Local Desktop Server & API Backend for SaveYourStorage.
Developed by Giuseppe Antonino Cotroneo (https://ko-fi.com/cotrox)

Provides native Windows dialogs, media streaming with Range requests,
and batch processing management.
"""

import argparse
import os
import sys
import json
import time
import webbrowser
import mimetypes
import secrets
import threading
import subprocess
import urllib.parse
import zipfile
from pathlib import Path
from http import HTTPStatus
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

from scanner import scan_target, format_size, VIDEO_EXTENSIONS, IMAGE_EXTENSIONS
from duplicates import AUDIO_EXTENSIONS, scan_duplicates
from engine import MediaEngine, validate_options
from components import ARCHIVE_SHA256, COMPONENTS_DIR, activate_components, remove_components
from windows_context import configure_context_menu

# App Directory
if getattr(sys, 'frozen', False):
    exe_dir = Path(sys.executable).resolve().parent
    meipass = Path(getattr(sys, '_MEIPASS', exe_dir)).resolve()
    if (meipass / "web").exists():
        BASE_DIR = meipass
    elif (exe_dir / "web").exists():
        BASE_DIR = exe_dir
    elif (exe_dir / "_internal" / "web").exists():
        BASE_DIR = exe_dir / "_internal"
    else:
        BASE_DIR = meipass
else:
    BASE_DIR = Path(__file__).resolve().parent

# Ensure the frontend and assets are available in source and packaged builds.
WEB_DIR = BASE_DIR / "web"
if not WEB_DIR.exists():
    for cand in [
        Path(getattr(sys, '_MEIPASS', '')).resolve() / "web" if getattr(sys, 'frozen', False) else None,
        Path(sys.executable).resolve().parent / "web" if getattr(sys, 'frozen', False) else None,
        Path(sys.executable).resolve().parent / "_internal" / "web" if getattr(sys, 'frozen', False) else None,
        Path(__file__).resolve().parent / "web"
    ]:
        if cand and cand.exists():
            WEB_DIR = cand
            break

ASSETS_DIR = BASE_DIR / "assets"
if not ASSETS_DIR.exists():
    for cand in [
        Path(getattr(sys, '_MEIPASS', '')).resolve() / "assets" if getattr(sys, 'frozen', False) else None,
        Path(sys.executable).resolve().parent / "assets" if getattr(sys, 'frozen', False) else None,
        Path(sys.executable).resolve().parent / "_internal" / "assets" if getattr(sys, 'frozen', False) else None,
        Path(__file__).resolve().parent / "assets"
    ]:
        if cand and cand.exists():
            ASSETS_DIR = cand
            break

# Engine setup is shared with the component installer.

# Engine setup
engine = MediaEngine()
engine.locate_binaries()

# Component installer state
installer_lock = threading.Lock()
installer_state = {
    "is_installing": False,
    "status": "idle",  # "idle" | "downloading" | "extracting" | "completed" | "error"
    "progress": 0.0,
    "downloaded_bytes": 0,
    "total_bytes": 0,
    "message": ""
}

def component_status():
    binaries = engine.locate_binaries()
    managed = COMPONENTS_DIR / ARCHIVE_SHA256
    with installer_lock:
        installation = dict(installer_state)
    status = {
        "available": binaries["available"],
        "is_uninstalled": binaries["uninstalled"],
        "can_install": True,
        "installer": installation,
    }
    for name in ("ffmpeg", "ffprobe"):
        path = binaries[name]
        status[name] = {
            "installed": bool(path),
            "path": path,
            "source": ("managed" if Path(path).parent == managed else "system") if path else "missing",
        }
    return status


def install_worker():
    def on_progress(downloaded, total):
        with installer_lock:
            installer_state.update(
                progress=min(90.0, downloaded / total * 90.0) if total else 5.0,
                downloaded_bytes=downloaded,
                total_bytes=total,
                message=f"Download FFmpeg: {format_size(downloaded)}",
            )

    try:
        activate_components(on_progress)
        with installer_lock:
            installer_state.update(status="completed", progress=100.0,
                                   message="Componenti verificati e disponibili.")
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        with installer_lock:
            installer_state.update(status="error", message=f"Installazione fallita: {exc}")
    finally:
        with installer_lock:
            installer_state["is_installing"] = False


def start_install_components():
    with installer_lock:
        if installer_state["is_installing"]:
            return False
        installer_state.update(
            is_installing=True, status="downloading", progress=0.0, downloaded_bytes=0,
            total_bytes=0, message="Preparazione dei componenti..."
        )
        try:
            threading.Thread(target=install_worker, daemon=True).start()
        except RuntimeError:
            installer_state.update(is_installing=False, status="error",
                                   message="Impossibile avviare l'installazione.")
            raise
        return True

# Processing State Manager
class ProcessManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.is_running = False
        self.cancel_requested = False
        self.items = []
        self.output_dir = ""
        self.options = {}
        self.current_index = -1
        self.current_item_progress = 0.0
        self.current_status_text = "In attesa"
        self.total_saved_bytes = 0
        self.total_processed_original_bytes = 0
        self.total_processed_output_bytes = 0
        self.start_time = 0.0
        self.worker_thread = None

    def reset(self, items, output_dir, options):
        with self.lock:
            engine.cancel_requested = False
            self.is_running = True
            self.cancel_requested = False
            self.items = items
            self.output_dir = output_dir
            self.options = options
            self.current_index = 0
            self.current_item_progress = 0.0
            self.current_status_text = "Inizializzazione..."
            self.total_saved_bytes = 0
            self.total_processed_original_bytes = 0
            self.total_processed_output_bytes = 0
            self.start_time = time.time()

    def get_status(self):
        with self.lock:
            total_items = len(self.items)
            completed_items = sum(1 for item in self.items if item.get("status") in ["done", "error"])
            overall_pct = (completed_items / total_items * 100.0) if total_items > 0 else 0.0

            overall_saved_pct = 0.0
            if self.total_processed_original_bytes > 0:
                overall_saved_pct = round(
                    (self.total_saved_bytes / self.total_processed_original_bytes) * 100.0, 1
                )

            return {
                "is_running": self.is_running,
                "current_index": self.current_index,
                "total_items": total_items,
                "completed_items": completed_items,
                "overall_progress": round(overall_pct, 1),
                "current_item_progress": round(self.current_item_progress, 1),
                "current_status_text": self.current_status_text,
                "total_saved_bytes": self.total_saved_bytes,
                "total_saved_formatted": format_size(self.total_saved_bytes),
                "total_saved_percentage": overall_saved_pct,
                "items": [dict(item) for item in self.items]
            }

    def cancel(self):
        with self.lock:
            self.cancel_requested = True
            self.current_status_text = "Interruzione in corso..."
        engine.cancel()

    def worker_loop(self):
        total = len(self.items)
        for idx, item in enumerate(self.items):
            if self.cancel_requested:
                break

            with self.lock:
                self.current_index = idx
                self.current_item_progress = 0.0
                self.current_status_text = f"Elaborazione ({idx + 1}/{total}): {item['name']}"
                item["status"] = "processing"

            def item_progress_cb(pct, status_text):
                with self.lock:
                    self.current_item_progress = pct
                    self.current_status_text = f"({idx + 1}/{total}) {item['name']} - {pct:.0f}%"

            try:
                result = engine.process_item(
                    item=item,
                    output_dir=self.output_dir,
                    options=self.options,
                    progress_callback=item_progress_cb
                )

                with self.lock:
                    item["status"] = "done"
                    item["output_path"] = result["output_path"]
                    item["output_size_bytes"] = result["output_size_bytes"]
                    item["output_size_formatted"] = format_size(result["output_size_bytes"])
                    item["saved_bytes"] = result["saved_bytes"]
                    item["saved_percentage"] = result["saved_percentage"]

                    self.total_saved_bytes += result["saved_bytes"]
                    self.total_processed_original_bytes += item["size_bytes"]
                    self.total_processed_output_bytes += result["output_size_bytes"]

            except Exception as e:
                with self.lock:
                    item["status"] = "error"
                    item["error_message"] = str(e)
                    self.current_status_text = f"Errore su {item['name']}: {e}"

        with self.lock:
            self.is_running = False
            if self.cancel_requested:
                self.current_status_text = "Operazione annullata dall'utente."
            elif any(item["status"] == "error" for item in self.items):
                self.current_status_text = "Elaborazione conclusa con errori."
            else:
                self.current_status_text = "Operazioni completate con successo!"

manager = ProcessManager()

def ask_native_file():
    """Triggers native Windows open file dialog."""
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    
    filetypes = [
        ("File multimediali", "*.mp4;*.mov;*.mkv;*.avi;*.webm;*.flv;*.wmv;*.jpg;*.jpeg;*.png;*.webp;*.bmp;*.heic"),
        ("Tutti i video", "*.mp4;*.mov;*.mkv;*.avi;*.webm;*.flv;*.wmv;*.ts;*.3gp"),
        ("Tutte le immagini", "*.jpg;*.jpeg;*.png;*.webp;*.bmp;*.tiff;*.heic;*.gif"),
        ("Tutti i file", "*.*")
    ]
    selected = filedialog.askopenfilename(
        title="Seleziona un video o una foto da ottimizzare",
        filetypes=filetypes
    )
    root.destroy()
    return selected

def ask_native_folder(title="Seleziona la cartella con i file da elaborare"):
    """Triggers native Windows open folder dialog."""
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    try:
        return filedialog.askdirectory(title=title, mustexist=True)
    finally:
        root.destroy()

def ask_native_output_folder(initial_dir=""):
    """Triggers native Windows output folder selection."""
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    selected = filedialog.askdirectory(
        title="Seleziona la cartella di destinazione per i file ottimizzati",
        initialdir=initial_dir or None
    )
    root.destroy()
    return selected

def open_folder_in_explorer(folder_path):
    p = Path(folder_path).resolve()
    if p.is_dir():
        if os.name == 'nt':
            os.startfile(str(p))
        else:
            subprocess.run(["xdg-open", str(p)])
        return True
    return False


class SaveYourStorageServer(ThreadingHTTPServer):
    def __init__(self, address):
        super().__init__(address, SaveYourStorageHTTPHandler)
        self.launch_token = secrets.token_urlsafe(32)
        self.session_token = secrets.token_urlsafe(32)
        self.last_activity = time.monotonic()
        self.selection_lock = threading.Lock()
        self.media_items = {}
        self.output_directory = None
        self.duplicate_root = None
        self.quarantine_directory = None
        self.duplicate_lock = threading.Lock()
        self.duplicate_report = None
        self.file_operation_lock = threading.Lock()

    def select_media(self, target, probe_meta=True):
        result = scan_target(str(target), ffprobe_bin=engine.ffprobe_bin, probe_meta=probe_meta)
        items = result["items"]
        for item in items:
            item["id"] = secrets.token_urlsafe(24)
        output = Path(items[0]["path"]).parent / "SaveYourStorage_Output" if items else None
        with self.selection_lock:
            self.media_items = {item["id"]: dict(item) for item in items}
            self.output_directory = output
        result["output_dir"] = str(output) if output else ""
        return result


class SaveYourStorageHTTPHandler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, format, *args):
        # Silence routine static asset logs, log only errors or important requests
        pass

    def send_json(self, data, status_code=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        super().end_headers()

    def is_local_request(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get("Origin")
        return (
            self.headers.get("Host") == host
            and self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin")
            and origin in (None, f"http://{host}")
        )

    def is_session_request(self):
        authorization = self.headers.get("Authorization", "")
        authorized = authorization.isascii() and secrets.compare_digest(
            authorization, f"Bearer {self.server.session_token}"
        )
        if authorized:
            self.server.last_activity = time.monotonic()
        return authorized

    def do_GET(self):
        if not self.is_local_request():
            return self.send_error(403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # Media elements cannot set Authorization headers. Their URLs use
        # unguessable identifiers issued after the user selects files.
        if path.startswith("/api/") and path != "/api/duplicates/preview" and not self.is_session_request():
            return self.send_json({"error": "Sessione scaduta. Riapri l'app."}, status_code=403)

        if path == "/api/startup-file":
            target = getattr(self.server, "startup_file", None)
            if target is None:
                return self.send_json({})
            try:
                return self.send_json(self.server.select_media(target))
            except (OSError, ValueError) as exc:
                return self.send_json({"error": str(exc)}, status_code=400)

        if path == "/api/status":
            return self.send_json(manager.get_status())

        if path == "/api/system-info" or path == "/api/install-status":
            return self.send_json(component_status())

        if path == "/api/duplicates/preview":
            report = self.server.duplicate_report
            if not report or query.get("report", [""])[0] != report.id:
                return self.send_error(404)
            try:
                file = report.preview(query.get("group", [""])[0], query.get("file", [""])[0])
                if file.preview_kind() == "text":
                    with file.path.open("rb") as source:
                        content = source.read(8193)
                    encoding = "utf-16" if content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                    if encoding != "utf-16" and b"\x00" in content:
                        return self.send_error(415)
                    return self.send_json({
                        "text": content[:8192].decode(encoding, errors="replace"),
                        "truncated": len(content) > 8192,
                    })
            except (OSError, ValueError):
                return self.send_error(404)
            try:
                return self.handle_media_preview(file.path, extra_extensions=AUDIO_EXTENSIONS)
            except (OSError, ValueError):
                self.close_connection = True
                return

        if path == "/media-preview":
            with self.server.selection_lock:
                item = self.server.media_items.get(query.get("id", [""])[0])
            if item is None:
                return self.send_error(404)
            return self.handle_media_preview(item["path"])

        # Static assets
        if path == "/privacy":
            privacy = (BASE_DIR / "PRIVACY.md").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(privacy)))
            self.end_headers()
            self.wfile.write(privacy)
            return
        if path == "/" or path == "/index.html":
            file_to_serve = WEB_DIR / "index.html"
        elif path.startswith("/assets/"):
            file_to_serve = ASSETS_DIR / path.removeprefix("/assets/")
        else:
            rel = path.lstrip("/")
            file_to_serve = WEB_DIR / rel

        try:
            file_to_serve = file_to_serve.resolve()
            allowed_roots = (WEB_DIR.resolve(), ASSETS_DIR.resolve())
            if not any(file_to_serve == root or root in file_to_serve.parents for root in allowed_roots):
                self.send_error(403, "Forbidden")
                return
        except OSError:
            self.send_error(400, "Invalid path")
            return

        if file_to_serve.exists() and file_to_serve.is_file():
            mime_type, _ = mimetypes.guess_type(str(file_to_serve))
            if not mime_type:
                mime_type = "application/octet-stream"
            
            try:
                with open(file_to_serve, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except Exception as e:
                self.send_error(500, str(e))
        else:
            self.send_error(404, "Not Found")

    def handle_media_preview(self, media_path_str, extra_extensions=frozenset()):
        """Streams media files with HTTP 206 Partial Content (Range) support."""
        media_file = Path(media_path_str)
        try:
            available = media_file.is_file() and media_file.resolve(strict=True) == media_file
        except OSError:
            available = False
        if not available or media_file.suffix.lower() not in VIDEO_EXTENSIONS | IMAGE_EXTENSIONS | extra_extensions:
            self.send_error(404, "Media file non trovato")
            return

        file_size = media_file.stat().st_size
        mime_type, _ = mimetypes.guess_type(str(media_file))
        if not mime_type:
            mime_type = "video/mp4"

        range_header = self.headers.get("Range")
        if range_header:
            try:
                unit, bounds = range_header.split("=", 1)
                first, last = bounds.strip().split("-", 1)
                if unit != "bytes":
                    raise ValueError
                if first:
                    start = int(first)
                    end = min(int(last), file_size - 1) if last else file_size - 1
                else:
                    start = max(file_size - int(last), 0)
                    end = file_size - 1
                if not 0 <= start <= end:
                    raise ValueError
            except ValueError:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return

            length = end - start + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", mime_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            with open(media_file, "rb") as f:
                f.seek(start)
                bytes_to_send = length
                chunk_size = 64 * 1024
                while bytes_to_send > 0:
                    read_len = min(chunk_size, bytes_to_send)
                    chunk = f.read(read_len)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    bytes_to_send -= len(chunk)
        else:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(file_size))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            with open(media_file, "rb") as f:
                chunk_size = 64 * 1024
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    self.wfile.write(chunk)

    def do_POST(self):
        if not self.is_local_request():
            return self.send_error(403)
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/session":
            code = self.headers.get("X-Launch-Code", "")
            with self.server.selection_lock:
                launch_token = self.server.launch_token
                if launch_token and code.isascii() and secrets.compare_digest(code, launch_token):
                    self.server.launch_token = None
                    self.server.last_activity = time.monotonic()
                    return self.send_json({"token": self.server.session_token})
            return self.send_json({"error": "Riapri l'app per avviare una nuova sessione."}, status_code=403)
        if not self.is_session_request():
            return self.send_json({"error": "Sessione scaduta. Riapri l'app."}, status_code=403)

        try:
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length < 0 or self.headers.get("Transfer-Encoding"):
                raise ValueError
            if content_length > 4 * 1024 * 1024:
                return self.send_json({"error": "Richiesta troppo grande."}, status_code=413)
            if content_length and self.headers.get_content_type() != "application/json":
                return self.send_json({"error": "Atteso un corpo JSON."}, status_code=415)
            body = json.loads(self.rfile.read(content_length)) if content_length else {}
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.send_json({"error": "Richiesta non valida."}, status_code=400)

        if path.startswith("/api/duplicates/"):
            return self.handle_duplicates(path, body)

        if path == "/api/browse-file":
            selected = ask_native_file()
            if not selected:
                return self.send_json({"selected": False, "path": ""})
            try:
                scanned = self.server.select_media(selected)
                return self.send_json({"selected": True, "path": selected, "data": scanned})
            except Exception as e:
                return self.send_json({"selected": True, "path": selected, "error": str(e)}, status_code=400)

        elif path == "/api/browse-folder":
            selected = ask_native_folder()
            if not selected:
                return self.send_json({"selected": False, "path": ""})
            try:
                scanned = self.server.select_media(selected, probe_meta=False)
                return self.send_json({"selected": True, "path": selected, "data": scanned})
            except Exception as e:
                return self.send_json({"selected": True, "path": selected, "error": str(e)}, status_code=400)

        elif path == "/api/browse-output-folder":
            with self.server.selection_lock:
                initial_dir = self.server.output_directory
            selected = ask_native_output_folder(str(initial_dir) if initial_dir else "")
            if not selected:
                return self.send_json({"selected": False, "path": ""})
            folder = Path(selected).resolve()
            with self.server.selection_lock:
                self.server.output_directory = folder
            return self.send_json({"selected": True, "path": str(folder)})

        elif path == "/api/open-folder":
            requested = body.get("path")
            with self.server.selection_lock:
                folders = (self.server.output_directory, self.server.quarantine_directory)
            target = next((folder for folder in folders if folder is not None and requested == str(folder)), None)
            success = target is not None and target.resolve() == target and open_folder_in_explorer(target)
            return self.send_json({"success": success})

        elif path == "/api/install-components":
            started = start_install_components()
            return self.send_json({"started": started, "components": component_status()})

        elif path == "/api/uninstall-components":
            with self.server.file_operation_lock, installer_lock:
                if manager.is_running or installer_state["is_installing"]:
                    return self.send_json({"error": "Attendi la fine dell'operazione in corso."}, status_code=409)
                try:
                    remove_components()
                    installer_state.update(status="idle", progress=0.0, message="", downloaded_bytes=0, total_bytes=0)
                except OSError as exc:
                    return self.send_json({"error": f"Rimozione componenti fallita: {exc}"}, status_code=500)
            return self.send_json({"status": "uninstalled", "components": component_status()})

        elif path == "/api/process":
            item_ids = body.get("item_ids")
            options = body.get("options", {})
            if not isinstance(item_ids, list) or not item_ids or any(not isinstance(item, str) for item in item_ids):
                return self.send_json({"error": "Seleziona i file da elaborare."}, status_code=400)
            try:
                validate_options(options)
            except ValueError as exc:
                return self.send_json({"error": str(exc)}, status_code=400)
            item_ids_set = set(item_ids)
            with self.server.selection_lock:
                selected = self.server.media_items
                output_dir = self.server.output_directory
                if output_dir is None or len(item_ids_set) != len(item_ids) or not item_ids_set <= selected.keys():
                    return self.send_json({"error": "La selezione è scaduta. Seleziona nuovamente i file."}, status_code=409)
                items = [dict(selected[item_id]) for item_id in item_ids]
            if output_dir.resolve() != output_dir:
                return self.send_json({"error": "La cartella di destinazione è cambiata."}, status_code=409)
            output_dir = str(output_dir)

            if not self.server.file_operation_lock.acquire(blocking=False):
                return self.send_json({"error": "Attendi la fine dello spostamento delle copie."}, status_code=409)
            try:
                if manager.is_running:
                    return self.send_json({"error": "Un'elaborazione è già in corso"}, status_code=409)
                if not component_status()["available"]:
                    return self.send_json({"error": "Installa FFmpeg e FFprobe dalle Impostazioni."}, status_code=412)
                manager.reset(items, output_dir, options)
                thread = threading.Thread(target=manager.worker_loop, daemon=True)
                manager.worker_thread = thread
                thread.start()
            finally:
                self.server.file_operation_lock.release()

            return self.send_json({"status": "started", "output_dir": output_dir})

        elif path == "/api/cancel":
            with self.server.file_operation_lock:
                if manager.is_running:
                    manager.cancel()
            return self.send_json({"status": "cancelling"})

        else:
            self.send_error(404, "Not Found")

    def handle_duplicates(self, path, body):
        if not isinstance(body, dict):
            return self.send_json({"error": "Richiesta non valida."}, status_code=400)
        if path == "/api/duplicates/browse":
            try:
                selected = ask_native_folder("Seleziona la cartella in cui cercare i duplicati")
                if not selected:
                    return self.send_json({"path": ""})
                with self.server.selection_lock:
                    self.server.duplicate_root = Path(selected).resolve(strict=True)
                return self.send_json({"path": str(self.server.duplicate_root)})
            except Exception as exc:
                return self.send_json({"error": str(exc)}, status_code=500)

        if not self.server.duplicate_lock.acquire(blocking=False):
            return self.send_json({"error": "Un'operazione sui duplicati è già in corso."}, status_code=409)
        try:
            if path == "/api/duplicates/scan":
                target = body.get("path")
                with self.server.selection_lock:
                    root = self.server.duplicate_root
                if root is None or target != str(root) or root.resolve(strict=True) != root:
                    raise ValueError("Scegli una cartella da analizzare.")
                report = scan_duplicates(root)
                self.server.duplicate_report = report
                return self.send_json(report.describe())

            if path == "/api/duplicates/quarantine":
                report = self.server.duplicate_report
                if not report or report.id != body.get("report"):
                    return self.send_json({"error": "Il report è scaduto. Ripeti la scansione."}, status_code=409)
                with self.server.file_operation_lock:
                    if manager.is_running:
                        return self.send_json({"error": "Attendi la fine dell'ottimizzazione prima di spostare le copie."}, status_code=409)
                    result = report.quarantine(body.get("selection"))
                if result["destination"]:
                    with self.server.selection_lock:
                        self.server.quarantine_directory = Path(result["destination"])
                return self.send_json(result)

            return self.send_error(404)
        except (OSError, ValueError) as exc:
            return self.send_json({"error": str(exc)}, status_code=400)
        finally:
            self.server.duplicate_lock.release()

def open_desktop_window(url):
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        program_files = os.environ.get(variable)
        if program_files:
            edge = Path(program_files) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if edge.is_file():
                subprocess.Popen([str(edge), f"--app={url}", "--window-size=1160,860"])
                return
    webbrowser.open(url)


def run_server(port=5678, desktop=False, startup_file=None):
    with SaveYourStorageServer(("127.0.0.1", port)) as httpd:
        httpd.startup_file = startup_file
        url = f"http://127.0.0.1:{httpd.server_port}/#session={httpd.launch_token}"
        if desktop:
            open_desktop_window(url)
            def close_when_idle():
                while True:
                    time.sleep(15)
                    if (time.monotonic() - httpd.last_activity > 180 and not manager.is_running
                            and not installer_state["is_installing"] and not httpd.duplicate_lock.locked()):
                        httpd.shutdown()
                        return

            threading.Thread(target=close_when_idle, daemon=True).start()
        else:
            print(f"[SaveYourStorage] Apri {url}", flush=True)
        httpd.serve_forever()


def main():
    parser = argparse.ArgumentParser(description="SaveYourStorage")
    parser.add_argument("port", type=int, nargs="?", help="Porta del server locale")
    parser.add_argument("--desktop", action="store_true", help="Apri la finestra dell'app")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--open", type=Path, dest="startup_file")
    actions.add_argument("--install-context-menu", action="store_true")
    actions.add_argument("--remove-context-menu", action="store_true")
    args = parser.parse_args()

    if args.install_context_menu or args.remove_context_menu:
        if sys.platform != "win32":
            parser.error("Il menu contestuale è disponibile su Windows.")
        configure_context_menu(args.install_context_menu)
        return

    desktop = getattr(sys, "frozen", False) or args.desktop or args.startup_file is not None
    startup_file = args.startup_file
    if startup_file is not None:
        startup_file = startup_file.resolve()
        if not startup_file.is_file() or startup_file.suffix.lower() not in VIDEO_EXTENSIONS | IMAGE_EXTENSIONS:
            parser.error("Seleziona un file video o immagine supportato.")

    port = args.port if args.port is not None else (0 if desktop else 5678)
    run_server(port, desktop, startup_file)


if __name__ == "__main__":
    main()
