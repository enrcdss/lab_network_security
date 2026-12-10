import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

HOST = "0.0.0.0"
PORT = 8080

notes = {}
next_id = 1
notes_lock = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def send_text(self, status, text):
        body = text.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        self.wfile.write(body)

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path

        if path == "/":
            self.send_text(200, "OK\n")
            return

        if path == "/echo":
            params = parse_qs(url.query, keep_blank_values=True)
            msg = params.get("msg", [""])[0]
            self.send_json(200, {"msg": msg})
            return

        if path == "/notes":
            self.send_method_not_allowed("POST")
            return

        note_id = self.get_note_id(path)

        if note_id is None:
            self.send_json(404, {"error": "Not Found"})
            return

        with notes_lock:
            text = notes.get(note_id)

        if text is None:
            self.send_json(404, {"error": "Not Found"})
            return

        self.send_json(200, {"id": note_id, "text": text})

    def do_POST(self):
        global next_id

        path = urlsplit(self.path).path

        if path != "/notes":
            self.send_json(404, {"error": "Not Found"})
            return

        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()

        if media_type != "application/json":
            self.send_json(415, {"error": "Unsupported Media Type"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))

            if length <= 0:
                raise ValueError("Empty or invalid body length")

            raw_body = self.rfile.read(length)
            data = json.loads(raw_body.decode("utf-8"))

        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "Invalid JSON"})
            return

        if not isinstance(data, dict):
            self.send_json(400, {"error": "Expected a JSON object"})
            return

        if "text" not in data or not isinstance(data["text"], str):
            self.send_json(400, {"error": "text must be a string"})
            return

        with notes_lock:
            note_id = next_id
            next_id += 1
            notes[note_id] = data["text"]

        self.send_json(201, {"id": note_id})

    def get_note_id(self, path):
        prefix = "/notes/"

        if not path.startswith(prefix):
            return None

        value = path[len(prefix):]

        if not value or any(char not in "0123456789" for char in value):
            return None

        try:
            return int(value)
        except ValueError:
            return None

    def do_DELETE(self):
        path = urlsplit(self.path).path

        if path == "/notes":
            self.send_method_not_allowed("POST")
            return

        note_id = self.get_note_id(path)

        if note_id is None:
            self.send_json(404, {"error": "Not Found"})
            return

        with notes_lock:
            text = notes.pop(note_id, None)

        if text is None:
            self.send_json(404, {"error": "Not Found"})
            return

        self.send_response(204)
        self.end_headers()

    def send_method_not_allowed(self, allowed):
        self.send_response(405)
        self.send_header("Allow", allowed)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def reject_method(self):
        path = urlsplit(self.path).path

        if path == "/notes":
            self.send_method_not_allowed("POST")
        elif self.get_note_id(path) is not None:
            self.send_method_not_allowed("GET, DELETE")
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_PUT(self):
        self.reject_method()

    def do_PATCH(self):
        self.reject_method()

    def do_HEAD(self):
        self.reject_method()

    def do_OPTIONS(self):
        self.reject_method()


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        print(f"Server HTTP in ascolto sulla porta {PORT}")
        server.serve_forever()
