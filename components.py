"""Install the exact, verified Windows build of FFmpeg used by the app."""

import hashlib
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

COMPONENTS_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SaveYourStorage" / "components"
RELEASE = "autobuild-2026-12-03-12-48"
ARCHIVE_NAME = "ffmpeg-n8.1.4-win64-gpl-8.1.zip"
ARCHIVE_SHA256 = "c20a76695d3f14e1a2fb5923782522d58ebda1937ec97c077ae39a5b388aa517"
ARCHIVE_URL = f"https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/{RELEASE}/{ARCHIVE_NAME}"
MAX_ARCHIVE_BYTES = 225 * 1024 * 1024
BINARIES = ("ffmpeg.exe", "ffprobe.exe")


def activate_components(progress=None):
    """Publish both verified binaries as one directory and then enable them."""
    destination = COMPONENTS_DIR / ARCHIVE_SHA256
    COMPONENTS_DIR.mkdir(parents=True, exist_ok=True)
    if not all((destination / name).is_file() for name in BINARIES):
        with tempfile.TemporaryDirectory(prefix="download-", dir=COMPONENTS_DIR) as work_dir:
            work = Path(work_dir)
            archive = work / ARCHIVE_NAME
            digest = hashlib.sha256()
            request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "SaveYourStorage"})
            with urllib.request.urlopen(request, timeout=30) as response, archive.open("xb") as output:
                total = int(response.headers.get("Content-Length", 0))
                if total > MAX_ARCHIVE_BYTES:
                    raise ValueError("L'archivio FFmpeg supera le dimensioni previste.")
                downloaded = 0
                while chunk := response.read(1024 * 1024):
                    downloaded += len(chunk)
                    if downloaded > MAX_ARCHIVE_BYTES:
                        raise ValueError("L'archivio FFmpeg supera le dimensioni previste.")
                    digest.update(chunk)
                    output.write(chunk)
                    if progress:
                        progress(downloaded, total)
            if digest.hexdigest() != ARCHIVE_SHA256:
                raise ValueError("Verifica di integrità SHA-256 di FFmpeg fallita.")

            staging = work / "verified"
            staging.mkdir()
            with zipfile.ZipFile(archive) as package:
                for name in BINARIES:
                    matches = [info for info in package.infolist()
                               if PurePosixPath(info.filename).parts[-2:] == ("bin", name)]
                    if len(matches) != 1:
                        raise ValueError(f"L'archivio FFmpeg non contiene una copia univoca di {name}.")
                    with package.open(matches[0]) as source, (staging / name).open("xb") as output:
                        shutil.copyfileobj(source, output)
            try:
                staging.rename(destination)
            except OSError:
                if not all((destination / name).is_file() for name in BINARIES):
                    raise
    (COMPONENTS_DIR / "uninstalled.flag").unlink(missing_ok=True)
    return destination


def remove_components():
    COMPONENTS_DIR.mkdir(parents=True, exist_ok=True)
    destination = COMPONENTS_DIR / ARCHIVE_SHA256
    if destination.is_dir():
        with tempfile.TemporaryDirectory(prefix="uninstall-", dir=COMPONENTS_DIR) as work_dir:
            destination.rename(Path(work_dir) / "removed")
    (COMPONENTS_DIR / "uninstalled.flag").touch(exist_ok=True)
    # Also remove the files left by releases that stored unverified binaries here.
    for name in BINARIES:
        (COMPONENTS_DIR / name).unlink(missing_ok=True)
