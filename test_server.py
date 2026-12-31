"""Check the real local HTTP server and bundled demo, without browser dependencies."""
import json
from pathlib import Path
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn
from app import app, local_socket


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sock = local_socket()
        cls.url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        cls.worker = threading.Thread(target=cls.server.run, kwargs={"sockets": [sock]}, daemon=True)
        cls.worker.start()
        for _ in range(200):
            if cls.server.started:
                break
            time.sleep(.05)
        else:
            raise RuntimeError("Server did not start")
        cls.photo = Path(__file__).with_name("static").joinpath("r8.webp").read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.worker.join(10)

    def fetch(self, route, data=None):
        with urlopen(Request(self.url+route, data=data), timeout=180) as response:
            return response.read()

    def test_assets_and_labels(self):
        self.assertIn(b"TorqueVision", self.fetch("/"))
        for file in ("style.css", "app.js", "r8.webp"):
            self.assertTrue(self.fetch("/static/"+file))
        for name in ("sls.webp", "apex.webp"):
            with self.subTest(name=name), urlopen(self.url+"/static/"+name, timeout=10) as response:
                self.assertEqual(response.headers.get_content_type(), "image/webp")
                data = response.read()
                self.assertLessEqual(len(data), 12_000_000)
                self.assertEqual(data[:4]+data[8:12], b"RIFFWEBP")
        self.assertEqual(len(json.loads(self.fetch("/labels"))["classes"]), 196)

    def test_second_instance(self):
        with local_socket() as second:
            self.assertNotEqual(self.url, f"http://127.0.0.1:{second.getsockname()[1]}")

    def test_recovery(self):
        for path, body, status in [
            ("/compare", b"invalid", 400),
            ("/compare?boxes=0,0,2,1", self.photo, 400),
            ("/compare?boxes="+";".join(["0,0,1,1"]*13), self.photo, 400),
            ("/compare", b"x"*12_000_001, 413),
        ]:
            with self.assertRaises(HTTPError) as error:
                self.fetch(path, body)
            self.assertEqual(error.exception.code, status)
        self.assertEqual(len(json.loads(self.fetch("/compare", self.photo))), 1)

    def test_map_and_comparison(self):
        views = json.loads(self.fetch("/compare?boxes=0.4,0.4,0.6,0.6", self.photo))
        self.assertEqual(len(views), 2)
        result = json.loads(self.fetch("/explain", self.photo))
        self.assertEqual(result["label"], views[0]["top"][0][0])
        self.assertEqual(len(result["drops"]), 36)
        self.assertTrue(all(-1 <= v <= 1 for v in result["drops"]))
