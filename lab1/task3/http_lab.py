import ssl
import json
import secrets
import threading
from http.cookies import SimpleCookie, CookieError
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

HOST = "0.0.0.0"
PORT = 8443

BASE_DIR = Path(__file__).resolve().parent

sessions = {}
sessions_lock = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/":
            self.send_json(200, {"message": "HTTPS funziona"})
            return

        if path == "/me":
            cookie = SimpleCookie()

            try:
                cookie.load(self.headers.get("Cookie", ""))
            except CookieError:
                self.send_json(401, {"error": "Invalid session"})
                return

            session_cookie = cookie.get("session")

            if session_cookie is None:
                self.send_json(401, {"error": "Invalid session"})
                return

            token = session_cookie.value

            with sessions_lock:
                user = sessions.get(token)

            if user is None:
                self.send_json(401, {"error": "Invalid session"})
                return

            self.send_json(200, {"user": user})
            return

        self.send_json(404, {"error": "Not Found"})

    def send_json(self, status, data, cookie=None):
        body = json.dumps(data).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))

        if cookie is not None:
            self.send_header("Set-Cookie", cookie)

        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if urlsplit(self.path).path != "/login":
            self.send_json(404, {"error": "Not Found"})
            return

        media_type = (
            self.headers.get("Content-Type", "")
            .split(";", 1)[0]
            .strip()
            .lower()
        )

        if media_type != "application/json":
            self.send_json(415, {"error": "Expected application/json"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))

            if length <= 0:
                raise ValueError("Invalid body length")

            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))

        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "Invalid JSON"})
            return

        if not isinstance(data, dict):
            self.send_json(400, {"error": "Expected a JSON object"})
            return

        user = data.get("user")
        password = data.get("password")

        if not isinstance(user, str):
            self.send_json(400, {"error": "user must be a string"})
            return

        if password != "netsec":
            self.send_json(401, {"error": "Invalid credentials"})
            return

        token = secrets.token_urlsafe(32)

        with sessions_lock:
            sessions[token] = user

        cookie = SimpleCookie()
        cookie["session"] = token
        cookie["session"]["path"] = "/"
        cookie["session"]["secure"] = True
        cookie["session"]["httponly"] = True
        cookie["session"]["samesite"] = "Lax"

        self.send_json(
            200,
            {"message": "Logged in"},
            cookie=cookie["session"].OutputString(),
        )


if __name__ == "__main__":
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2

    context.load_cert_chain(
        certfile=str(BASE_DIR / "server.crt"),
        keyfile=str(BASE_DIR / "server.key"),
    )

    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        server.socket = context.wrap_socket(
            server.socket,
            server_side=True,
        )

        print(f"Server HTTPS in ascolto sulla porta {PORT}")
        server.serve_forever()
