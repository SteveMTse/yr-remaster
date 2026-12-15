"""A scripted HTTP server at the socket level, for the faults a real one shows: pauses, cuts and resets.

The fakes built on http.server can't stall before the headers, cut a reply mid-body or reset a connection;
LM Studio does all three when a model crashes, a Mac sleeps or the power goes. Tests here script each reply
as the bytes to send, the pauses between them, and how the connection ends.
"""

from __future__ import annotations

import http
import json
import socket
import struct
import threading
from collections import deque
from typing import Literal, TypeAlias

Step: TypeAlias = bytes | float | Literal["close", "reset"]
"""Bytes are sent as is, a float pauses that many seconds, "close" ends the connection, "reset" aborts it."""

STOP_SECONDS = 5.0


def head(status: int = 200, *, content_type: str = "application/json", length: int | None = None) -> bytes:
    """A reply's status line and headers; without `length` the body runs until the connection ends."""
    lines = [f"HTTP/1.1 {status} {http.HTTPStatus(status).phrase}", f"Content-Type: {content_type}"]
    lines.append(f"Content-Length: {length}" if length is not None else "Connection: close")
    return ("\r\n".join(lines) + "\r\n\r\n").encode()


def event(data: object) -> bytes:
    """One server-sent event carrying `data` as JSON."""
    return b"data: " + json.dumps(data).encode() + b"\n\n"


class RawServer:
    """Answers each connection, in its own thread, with the next scripted reply once it has read the request.

    A thread each, so that a reply still pausing after its client gave up doesn't hold up the next one.
    """

    def __init__(self) -> None:
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._listener.settimeout(0.05)
        self._replies: deque[tuple[Step, ...]] = deque()
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._handlers: list[threading.Thread] = []
        self.requests: list[bytes] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._listener.getsockname()[1]}"

    def reply(self, *steps: Step) -> None:
        """Script the reply to the next connection; a connection with no reply left is closed at once."""
        self._replies.append(steps)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Stop serving; scripted pauses in progress are cut short."""
        self._stopping.set()
        self._thread.join(STOP_SECONDS)
        for handler in self._handlers:
            handler.join(STOP_SECONDS)
        self._listener.close()

    def _serve(self) -> None:
        while not self._stopping.is_set():
            try:
                conn, _ = self._listener.accept()
            except TimeoutError:
                continue
            steps = self._replies.popleft() if self._replies else ()
            handler = threading.Thread(target=self._answer, args=(conn, steps), daemon=True)
            self._handlers.append(handler)
            handler.start()

    def _answer(self, conn: socket.socket, steps: tuple[Step, ...]) -> None:
        with conn:
            self.requests.append(_read_request(conn))
            self._play(conn, steps)

    def _play(self, conn: socket.socket, steps: tuple[Step, ...]) -> None:
        for step in steps:
            if isinstance(step, bytes):
                try:
                    conn.sendall(step)
                except OSError:
                    return  # The client gave up first, as the fault may have made it.
            elif isinstance(step, float):
                if self._stopping.wait(step):
                    return
            elif step == "reset":
                # A zero linger time makes close() send a reset instead of the orderly end of the stream.
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                return
            else:
                return


def _read_request(conn: socket.socket) -> bytes:
    """The request's head and body, read in full so that a reply never races the client's sending."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(65536)
        if not chunk:
            return data
        data += chunk
    head_bytes, _, body = data.partition(b"\r\n\r\n")
    length = 0
    for line in head_bytes.split(b"\r\n")[1:]:
        name, _, value = line.partition(b":")
        if name.strip().lower() == b"content-length":
            length = int(value)
    while len(body) < length:
        chunk = conn.recv(65536)
        if not chunk:
            break
        body += chunk
    return head_bytes + b"\r\n\r\n" + body
