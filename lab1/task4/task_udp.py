import asyncio
import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from aioquic.asyncio import QuicConnectionProtocol, serve
from aioquic.h3.connection import H3Connection
from aioquic.h3.events import HeadersReceived, DataReceived
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import (
    ProtocolNegotiated,
    StreamReset,
    ConnectionTerminated,
)

BASE_DIR = Path(__file__).resolve().parent


class HTTP3Server(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.http = None
        self.requests = {}

    def quic_event_received(self, event):
        if isinstance(event, ProtocolNegotiated):
            self.http = H3Connection(self._quic)

        if isinstance(event, StreamReset):
            self.requests.pop(event.stream_id, None)

        if isinstance(event, ConnectionTerminated):
            self.requests.clear()
            return

        if self.http is not None:
            for http_event in self.http.handle_event(event):
                self.handle_http_event(http_event)

    def handle_http_event(self, event):
        if isinstance(event, HeadersReceived):
            if event.stream_id not in self.requests:
                headers = dict(event.headers)

                self.requests[event.stream_id] = {
                    "method": headers.get(b":method", b""),
                    "path": headers.get(b":path", b"/").decode("utf-8"),
                    "hash": hashlib.sha256(),
                }

            if event.stream_ended:
                self.finish_request(event.stream_id)

        elif isinstance(event, DataReceived):
            request = self.requests.get(event.stream_id)

            if request is None:
                return

            request["hash"].update(event.data)

            if event.stream_ended:
                self.finish_request(event.stream_id)

    def finish_request(self, stream_id):
        request = self.requests.pop(stream_id)
        method = request["method"]
        path = urlsplit(request["path"]).path

        if method == b"GET" and path == "/":
            status, body = 200, b"OK"

        elif method == b"GET" and path == "/proto":
            status, body = 200, b"HTTP/3"

        elif method == b"POST" and path == "/hash":
            digest = request["hash"].hexdigest()
            status, body = 200, digest.encode("ascii")

        else:
            status, body = 404, b"Not Found"

        self.http.send_headers(
            stream_id=stream_id,
            headers=[
                (b":status", str(status).encode("ascii")),
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        )

        self.http.send_data(
            stream_id=stream_id,
            data=body,
            end_stream=True,
        )

        self.transmit()
        print(f"Stream {stream_id}: {method.decode()} {path} -> {status}")


async def main():
    configuration = QuicConfiguration(
        is_client=False,
        alpn_protocols=["h3"],
    )

    configuration.load_cert_chain(
        certfile=str(BASE_DIR / "server.crt"),
        keyfile=str(BASE_DIR / "server.key"),
    )

    server = await serve(
        host="0.0.0.0",
        port=4433,
        configuration=configuration,
        create_protocol=HTTP3Server,
    )

    print("HTTP/3 su UDP, porta 4433")

    try:
        await asyncio.Future()
    finally:
        server.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
