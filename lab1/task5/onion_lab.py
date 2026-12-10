from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

last_token = b""
token_lock = Lock()

class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.respond(200, b"OK\n")
        elif self.path == "/claim":
            with token_lock:
                body = last_token
            self.respond(200, body)
        else:
            self.respond(404, b"Not found\n")

    def do_POST(self):
        global last_token
        if self.path != "/claim":
            self.respond(404, b"Not found\n")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 <= length <= 1048576:
                raise ValueError
        except ValueError:
            self.respond(400, b"Invalid Content-Length\n")
            return
        body = self.rfile.read(length)
        if len(body) != length:
            self.respond(400, b"Incomplete body\n")
            return
        with token_lock:
            last_token = body
        self.respond(200, b"OK\n")

if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8090), Handler) as server:
        print("Listening on port 8090. Keep this process running.", flush=True)
        server.serve_forever()
