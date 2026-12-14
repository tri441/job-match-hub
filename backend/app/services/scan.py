"""ClamAV INSTREAM client. Fail-closed: anything but a clean verdict rejects the file."""
import socket
import struct

from fastapi import HTTPException

from ..core import settings


def scan(content: bytes) -> None:
    try:
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=30) as conn:
            conn.sendall(b"zINSTREAM\0" + struct.pack("!I", len(content)) + content + struct.pack("!I", 0))
            reply = b""
            while not reply.endswith(b"\0") and (chunk := conn.recv(4096)):
                reply += chunk
    except OSError:
        raise HTTPException(503, "scanner_unavailable")
    if reply.endswith(b" FOUND\0"):
        raise HTTPException(422, "virus_found")
    if reply != b"stream: OK\0":
        raise HTTPException(503, "scanner_unavailable")
