"""ShareSave converter: accepts authorized media bytes, never fetches arbitrary URLs."""
import hmac
import json
import os
import re
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
LIMIT = 64 * 1024 * 1024
OUTPUT_LIMIT = 128 * 1024 * 1024
TOKEN = os.getenv("SHARESAVE_TOKEN", "")
ORIGIN = os.getenv("SHARESAVE_ORIGIN", "https://ac-crypto25.github.io")
SLOTS = threading.BoundedSemaphore(2)
INPUTS = {
    "video/mp4": ("mov", "video"), "video/quicktime": ("mov", "video"),
    "video/webm": ("matroska", "video"), "audio/mp4": ("mov", "audio"),
    "audio/mpeg": ("mp3", "audio"), "audio/wav": ("wav", "audio"),
    "audio/x-wav": ("wav", "audio"), "audio/ogg": ("ogg", "audio"),
    "audio/flac": ("flac", "audio"), "image/png": ("png_pipe", "image"),
    "image/jpeg": ("jpeg_pipe", "image"), "image/webp": ("webp_pipe", "image")
}
OUTPUTS = {
    "mp4": ("video/mp4", ["-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]),
    "mp3": ("audio/mpeg", ["-map", "0:a:0", "-c:a", "libmp3lame", "-q:a", "2"]),
    "wav": ("audio/wav", ["-map", "0:a:0", "-c:a", "pcm_s16le"]),
    "png": ("image/png", ["-map", "0:v:0", "-frames:v", "1", "-c:v", "png"]),
    "jpg": ("image/jpeg", ["-map", "0:v:0", "-frames:v", "1", "-c:v", "mjpeg", "-q:v", "2"]),
}
ALLOWED = {"video": {"mp4", "mp3", "wav"}, "audio": {"mp3", "wav"}, "image": {"png", "jpg"}}

def command(mime, fmt, src, dest, height=None):
    if mime not in INPUTS or fmt not in OUTPUTS or fmt not in ALLOWED[INPUTS[mime][1]]:
        raise ValueError("Unsupported conversion for this media type.")
    if height is not None and (fmt != "mp4" or height not in (360, 480, 720, 1080)):
        raise ValueError("Unsupported video resolution.")
    scale = [] if height is None else ["-vf", f"scale=w='if(gt(iw,ih),-2,min(iw,{height}))':h='if(gt(iw,ih),min(ih,{height}),-2)'"]
    return ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-protocol_whitelist", "file,pipe", "-threads", "2", "-f", INPUTS[mime][0],
            "-i", str(src), "-map_metadata", "0", "-threads", "2",
            *OUTPUTS[fmt][1], *scale, "-fs", str(OUTPUT_LIMIT), str(dest)]

class Handler(BaseHTTPRequestHandler):
    server_version = "ShareSave/2"
    def log_message(self, *_):
        pass   # Do not retain submitted media or request metadata.
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if self.headers.get("Origin") == ORIGIN:
            self.send_header("Access-Control-Allow-Origin", ORIGIN)
            self.send_header("Vary", "Origin")
        super().end_headers()
    def payload(self, status, data, mime="application/json"):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_OPTIONS(self):
        if self.headers.get("Origin") != ORIGIN:
            return self.payload(403, {"error":"Origin not allowed."})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-ShareSave-Token, X-Confirm-Permission")
        self.send_header("Content-Length", "0")
        self.end_headers()
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self.payload(200, {"status":"ok","tokenRequired":bool(TOKEN),"maxBytes":LIMIT})
        if path in ("/", "/index.html"):
            return self.payload(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        static = {"/manifest.webmanifest":"application/manifest+json", "/sw.js":"text/javascript; charset=utf-8", "/icon-192.png":"image/png", "/icon-512.png":"image/png"}
        if path in static:
            return self.payload(200, (ROOT / path[1:]).read_bytes(), static[path])
        return self.payload(404, {"error":"Not found."})
    def do_POST(self):
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin not in (None, ORIGIN, "http://" + host, "https://" + host):
            return self.payload(403, {"error":"Origin not allowed."})
        if TOKEN and not hmac.compare_digest(self.headers.get("X-ShareSave-Token", "").encode(), TOKEN.encode()):
            return self.payload(401, {"error":"Invalid converter access token."})
        if self.headers.get("X-Confirm-Permission") != "yes":
            return self.payload(403, {"error":"Confirm download and conversion permission."})
        path = urlsplit(self.path).path
        match = re.fullmatch(r"/api/convert/(mp4|mp3|wav|png|jpg)", path)
        if not match:
            return self.payload(404, {"error":"Unknown conversion."})
        fmt = match[1]
        params = parse_qs(urlsplit(self.path).query)
        try:
            height = int(params["height"][0]) if "height" in params else None
            if height is not None and (fmt != "mp4" or height not in (360,480,720,1080)):
                raise ValueError
        except (ValueError, IndexError):
            return self.payload(400, {"error":"Invalid video resolution."})
        mime = self.headers.get("Content-Type", "").split(";")[0].lower().strip()
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= LIMIT:
                return self.payload(413, {"error":"Upload must be between 1 byte and 64 MB."})
            if mime not in INPUTS or fmt not in ALLOWED[INPUTS[mime][1]]:
                return self.payload(415, {"error":"Unsupported input or format."})
        except ValueError:
            return self.payload(400, {"error":"Invalid request."})
        if not SLOTS.acquire(blocking=False):
            return self.payload(429, {"error":"Converter busy. Try again later."})
        try:
            self.connection.settimeout(30)
            with tempfile.TemporaryDirectory(prefix="sharesave-") as temp:
                src, dest = Path(temp)/"input", Path(temp)/("output."+fmt)
                with src.open("wb") as f:
                    remaining = n
                    while remaining:
                        chunk = self.rfile.read(min(remaining, 65536))
                        if not chunk:
                            raise ValueError("Incomplete upload.")
                        f.write(chunk)
                        remaining -= len(chunk)
                subprocess.run(command(mime,fmt,src,dest,height), capture_output=True, check=True, timeout=60)
                if not dest.exists() or not 0 < dest.stat().st_size < OUTPUT_LIMIT:
                    raise ValueError("Output exceeds limit or is empty.")
                self.payload(200, dest.read_bytes(), OUTPUTS[fmt][0])
        except (subprocess.SubprocessError, OSError, ValueError):
            try:
                self.payload(422, {"error":"Conversion failed or exceeded its time or size limit."})
            except OSError:
                pass
        finally:
            SLOTS.release()

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    if host not in ("127.0.0.1", "localhost", "::1") and not TOKEN:
        raise SystemExit("Set SHARESAVE_TOKEN before exposing the converter.")
    port = int(os.getenv("PORT", "8000"))
    print(f"ShareSave listening at http://{host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
