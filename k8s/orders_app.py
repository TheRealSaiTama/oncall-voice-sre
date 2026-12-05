"""orders service for the demo shop. Plain stdlib so the image is just python:3.12-slim.
Reads /etc/orders/config.json, DB_PASSWORD from a Secret, talks to redis over raw RESP."""
import json, os, socket, sys, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

def log(level, msg):
    print(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {level} orders {msg}", flush=True)

CFG_PATH = "/etc/orders/config.json"
try:
    CFG = json.load(open(CFG_PATH))
except Exception as e:
    log("FATAL", f"ConfigError: cannot parse {CFG_PATH}: {e}")
    sys.exit(1)
VALID = {"upi", "card", "cod"}
if CFG.get("payment_mode") not in VALID:
    log("FATAL", f"ConfigError: unknown payment_mode '{CFG.get('payment_mode')}' in {CFG_PATH} (expected one of cod, card, upi)")
    sys.exit(1)

DB_PASSWORD = os.environ.get("DB_PASSWORD")
if not DB_PASSWORD:
    log("FATAL", "DB_PASSWORD is empty, refusing to start")
    sys.exit(1)

REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
warm_mb = int(os.environ.get("CACHE_WARM_MB", "16"))
log("INFO", f"warming product cache: {warm_mb} MiB")
_cache = bytearray(warm_mb * 1024 * 1024)
for i in range(0, len(_cache), 4096):
    _cache[i] = 1
log("INFO", f"cache warm done, payment_mode={CFG['payment_mode']} redis={REDIS_HOST}")

def redis_cmd(*parts):
    s = socket.create_connection((REDIS_HOST, 6379), timeout=1.5)
    try:
        payload = f"*{len(parts)}\r\n" + "".join(f"${len(str(p))}\r\n{p}\r\n" for p in parts)
        s.sendall(payload.encode())
        return s.recv(256).decode().strip()
    finally:
        s.close()

class H(BaseHTTPRequestHandler):
    def _send(self, code, body):
        b = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/healthz":
            return self._send(200, {"ok": True})
        if self.path == "/readyz":
            try:
                ok = redis_cmd("PING") == "+PONG"
            except Exception as e:
                log("ERROR", f"readyz: redis {REDIS_HOST}:6379 unreachable: {e}")
                ok = False
            return self._send(200 if ok else 503, {"ready": ok})
        if self.path.startswith("/api/orders"):
            try:
                n = redis_cmd("INCR", "orders").lstrip(":")
                return self._send(200, {"orders": int(n), "payment_mode": CFG["payment_mode"]})
            except Exception as e:
                log("ERROR", f"order failed: {e}")
                return self._send(502, {"error": "redis"})
        self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass

log("INFO", "listening on :8080")
ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
