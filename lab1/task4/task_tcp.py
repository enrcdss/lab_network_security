import hashlib
import ssl
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

BASE_DIR = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send_text(self, status, text):
        body = text.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Alt-Svc", 'h3=":4433"')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/":
            self.send_text(200, "OK")
        elif path == "/proto":
            self.send_text(200, "HTTP/1.1")
        else:
            self.send_text(404, "Not Found")

    def do_POST(self):
        if self.headers.get("Transfer-Encoding") is not None:
            self.close_connection = True
            self.send_text(501, "Transfer-Encoding not supported")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))

            if length < 0:
                raise ValueError("Negative length")

        except ValueError:
            self.close_connection = True
            self.send_text(400, "Invalid Content-Length")
            return

        body = self.rfile.read(length)

        if urlsplit(self.path).path != "/hash":
            self.send_text(404, "Not Found")
            return

        digest = hashlib.sha256(body).hexdigest()
        self.send_text(200, digest)


if __name__ == "__main__":
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.set_alpn_protocols(["http/1.1"])

    context.load_cert_chain(
        certfile=str(BASE_DIR / "server.crt"),
        keyfile=str(BASE_DIR / "server.key"),
    )

    with ThreadingHTTPServer(("0.0.0.0", 4433), Handler) as server:
        server.socket = context.wrap_socket(
            server.socket,
            server_side=True,
        )

        print("HTTPS su TCP, porta 4433")
        server.serve_forever()
