import ssl
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

HOST = "0.0.0.0"
PORT = 8444

BASE_DIR = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    def send_text(self, status, text):
        body = text.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlsplit(self.path).path != "/whoami":
            self.send_text(404, "Not Found")
            return

        certificate = self.connection.getpeercert()

        common_name = None

        for rdn in certificate.get("subject", ()):
            for attribute, value in rdn:
                if attribute == "commonName":
                    common_name = value
                    break

            if common_name is not None:
                break

        if common_name is None:
            self.send_text(400, "Client certificate has no Common Name")
            return

        self.send_text(200, common_name)


if __name__ == "__main__":
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2

    context.load_cert_chain(
        certfile=str(BASE_DIR / "server.crt"),
        keyfile=str(BASE_DIR / "server.key"),
    )

    context.load_verify_locations(
        cafile=str(BASE_DIR / "ca.crt"),
    )

    context.verify_mode = ssl.CERT_REQUIRED

    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        server.socket = context.wrap_socket(
            server.socket,
            server_side=True,
        )

        print(f"Server mTLS in ascolto sulla porta {PORT}")
        server.serve_forever()
