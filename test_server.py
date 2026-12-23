import io
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
import wave
from pathlib import Path
from server import command

ROOT = Path(__file__).resolve().parent

class CommandTests(unittest.TestCase):
    def test_allowed_formats(self):
        c = command("audio/wav", "mp3", "/tmp/in", "/tmp/out.mp3")
        self.assertEqual(c[0], "ffmpeg")
        self.assertIn("file,pipe", c)
        self.assertIn("libmp3lame", c)
        self.assertIn("-vf",command("video/mp4","mp4","input","output.mp4",360))
    def test_disallowed_formats(self):
        for mime,fmt in [("text/html","mp3"),("image/png","mp3"),("audio/wav","../../bad")]:
            with self.assertRaises(ValueError):
                command(mime,fmt,"input","output")

@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import socket
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0)); cls.port=sock.getsockname()[1]
        cls.url = f"http://127.0.0.1:{cls.port}"
        cls.process = subprocess.Popen([sys.executable,"server.py"],cwd=ROOT,env={**os.environ,"PORT":str(cls.port),"HOST":"127.0.0.1","SHARESAVE_TOKEN":""},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                with urllib.request.urlopen(cls.url+"/api/health",timeout=1) as r:
                    assert json.load(r)["status"]=="ok"
                break
            except OSError:
                time.sleep(.1)
        else:
            cls.process.terminate()
            raise RuntimeError("server failed to start")
        b=io.BytesIO()
        with wave.open(b,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b"\x00\x00"*4000)
        cls.wav=b.getvalue()
    @classmethod
    def tearDownClass(cls):
        cls.process.terminate(); cls.process.wait(timeout=5)
    def send(self, data, mime, fmt, confirm=True):
        h={"Content-Type":mime,"Origin":self.url}
        if confirm:h["X-Confirm-Permission"]="yes"
        req=urllib.request.Request(self.url+"/api/convert/"+fmt,data=data,headers=h)
        try:
            with urllib.request.urlopen(req,timeout=15) as r:return r.status,r.headers.get("Content-Type"),r.read()
        except urllib.error.HTTPError as e:return e.code,e.headers.get("Content-Type"),e.read()
    def test_wav_to_mp3(self):
        status,mime,data=self.send(self.wav,"audio/wav","mp3")
        self.assertEqual(status,200);self.assertEqual(mime,"audio/mpeg")
        self.assertGreater(len(data),100)
    def test_permission_required(self):
        self.assertEqual(self.send(self.wav,"audio/wav","mp3",False)[0],403)
    def test_pwa_assets(self):
        for path,mime in [("/manifest.webmanifest","application/manifest+json"),("/sw.js","text/javascript; charset=utf-8"),("/icon-192.png","image/png"),("/icon-512.png","image/png")]:
            with urllib.request.urlopen(self.url+path,timeout=5) as r:
                self.assertEqual(r.status,200)
                self.assertEqual(r.headers["Content-Type"],mime)
                self.assertGreater(len(r.read()),0)
    def test_nonmedia_rejected(self):
        self.assertEqual(self.send(b"not media","text/html","mp3")[0],415)
    def test_corrupt_media(self):
        self.assertEqual(self.send(b"not a wave file","audio/wav","mp3")[0],422)
    def test_video_resolution(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"sample.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=720x480:d=0.2","-c:v","libx264","-pix_fmt","yuv420p",str(path)],check=True)
            status,mime,data=self.send(path.read_bytes(),"video/mp4","mp4?height=360")
            self.assertEqual(status,200)
            self.assertEqual(mime,"video/mp4")
            out=Path(td)/"output.mp4";out.write_bytes(data)
            size=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",str(out)]).decode().strip()
            self.assertEqual(size,"540,360")
    def test_video_to_mp4(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"sample.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=64x64:d=0.2","-c:v","libx264","-pix_fmt","yuv420p",str(path)],check=True)
            status,mime,data=self.send(path.read_bytes(),"video/mp4","mp4")
            self.assertEqual(status,200);self.assertEqual(mime,"video/mp4")
            self.assertIn(b"ftyp",data[:24])

if __name__=="__main__":
    unittest.main()
