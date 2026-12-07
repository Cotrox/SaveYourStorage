import hashlib
import http.client
import io
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import components
from engine import MediaEngine
from scanner import scan_target
from server import SaveYourStorageServer


class LocalSessionTests(unittest.TestCase):
    def setUp(self):
        self.server = SaveYourStorageServer(("127.0.0.1", 0))
        self.worker = threading.Thread(target=self.server.serve_forever)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.worker.join)
        self.addCleanup(self.server.shutdown)

    def request(self, route, *, authorized=False, data=None, headers=None):
        headers = dict(headers or {})
        if authorized:
            headers["Authorization"] = f"Bearer {self.server.session_token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request("GET" if data is None else "POST", route,
                         None if data is None else json.dumps(data), headers)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_api_requires_session(self):
        self.assertEqual(self.request("/api/startup-file")[0], 403)
        self.assertEqual(self.request("/api/startup-file", authorized=True)[0], 200)
        self.assertEqual(self.request("/api/duplicates/scan", data={})[0], 403)

    def test_launch_code_can_only_be_used_once(self):
        code = self.server.launch_token
        status, body = self.request("/api/session", data={}, headers={"X-Launch-Code": code})
        self.assertEqual(status, 200)
        self.assertNotEqual(json.loads(body)["token"], code)
        self.assertEqual(self.request("/api/session", data={}, headers={"X-Launch-Code": code})[0], 403)

    def test_previews_and_duplicates_are_scoped_to_native_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            first = folder / "primo.mp4"
            first.write_bytes(b"video di prova")
            (folder / "secondo.mp4").write_bytes(first.read_bytes())
            scan = self.server.select_media(first, probe_meta=False)
            preview = "/media-preview?id=" + scan["items"][0]["id"]
            self.assertEqual(self.request(preview), (200, first.read_bytes()))
            self.assertEqual(self.request("/media-preview")[0], 404)
            self.assertEqual(self.request("/api/duplicates/scan", authorized=True,
                                          data={"path": str(folder)})[0], 400)
            with patch("server.ask_native_folder", return_value=str(folder)):
                self.assertEqual(self.request("/api/duplicates/browse", authorized=True, data={})[0], 200)
            status, body = self.request("/api/duplicates/scan", authorized=True, data={"path": str(folder)})
            self.assertEqual(status, 200)
            report = json.loads(body)
            group = report["groups"][0]
            keep, move = group["files"]
            status, body = self.request("/api/duplicates/quarantine", authorized=True,
                                        data={"report": report["id"], "selection": {group["id"]: [move["id"]]}})
            self.assertEqual(status, 200)
            self.assertTrue((folder / keep["relative_path"]).is_file())
            result = json.loads(body)
            self.assertEqual(result["moved"], [move["id"]])
            self.assertTrue((Path(result["destination"]) / move["relative_path"]).is_file())


class MediaTests(unittest.TestCase):
    def test_folder_conversion_reprobes_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            source = folder / "caffè.mp4"
            source.write_bytes(b"video di prova")
            item = scan_target(str(folder), probe_meta=False)["items"][0]
            self.assertFalse(item["has_audio"])
            engine = MediaEngine()
            for has_audio in (True, False):
                with self.subTest(has_audio=has_audio):
                    with patch("engine.get_media_probe", return_value={"has_audio": has_audio}) as probe:
                        def encode(command, duration, progress):
                            self.assertEqual("-an" in command, not has_audio)
                            Path(command[-1]).write_bytes(b"output")

                        with patch.object(engine, "run_encoder", side_effect=encode):
                            result = engine.process_item(item, str(folder / "output"), {"codec": "h264"})
                        probe.assert_called_once_with(str(source), engine.ffprobe_bin, strict=True)
                        self.assertTrue(Path(result["output_path"]).is_file())
            self.assertEqual(source.read_bytes(), b"video di prova")
            self.assertEqual(len(list((folder / "output").iterdir())), 2)


class ComponentTests(unittest.TestCase):
    def test_download_is_verified_before_installation(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as package:
            for name in components.BINARIES:
                package.writestr(f"ffmpeg/bin/{name}", name)
        contents = archive.getvalue()
        digest = hashlib.sha256(contents).hexdigest()

        def response(data):
            result = io.BytesIO(data)
            result.headers = {"Content-Length": str(len(data))}
            return result

        with tempfile.TemporaryDirectory() as directory, \
                patch.object(components, "COMPONENTS_DIR", Path(directory)), \
                patch.object(components, "ARCHIVE_SHA256", digest):
            with patch("components.urllib.request.urlopen", return_value=response(contents + b"!")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    components.activate_components()
            self.assertEqual(list(Path(directory).iterdir()), [])
            with patch("components.urllib.request.urlopen", return_value=response(contents)):
                location = components.activate_components()
            for name in components.BINARIES:
                self.assertEqual((location / name).read_text(), name)
            components.remove_components()
            self.assertFalse(location.exists())
            self.assertTrue((Path(directory) / "uninstalled.flag").is_file())
