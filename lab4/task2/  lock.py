import argparse
import socket
import struct
import zlib
from pathlib import Path

KEY = bytes.fromhex("b2ae729b15df0279df1b69")
COUNTER_FILE = Path(__file__).with_name("lock_counter.txt")

def xor(data):
    return bytes(a ^ b for a, b in zip(data, KEY))

def reserve_counter():
    counter = (
        int(COUNTER_FILE.read_text().strip())
        if COUNTER_FILE.exists()
        else 542
    )
    if not 542 <= counter <= 65535:
        raise ValueError("Counter outside valid range")
    COUNTER_FILE.write_text(str(counter + 1))
    return counter

def read_notification(stream, expected_handle):
    line = stream.readline(4096)
    if not line:
        raise ConnectionError("Checker closed the connection")
    text = line.decode().strip()
    print("Received:", text, flush=True)
    parts = text.split()
    if (
        len(parts) != 3
        or parts[0] != "NOTIFY"
        or int(parts[1], 16) != expected_handle
    ):
        raise ValueError("Unexpected notification")
    return bytes.fromhex(parts[2])

def handle_connection(conn, opcode):
    conn.settimeout(15)
    with conn.makefile("rwb") as stream:
        challenge = read_notification(stream, 0x0040)
        if len(challenge) != 4:
            raise ValueError("Challenge must contain four bytes")

        counter = reserve_counter()
        body = bytes([opcode]) + struct.pack("<H", counter) + challenge
        frame = xor(body + struct.pack("<I", zlib.crc32(body)))

        stream.write(f"WRITE 0x0043 {frame.hex()}\n".encode())
        stream.flush()
        print(f"Sent opcode=0x{opcode:02x}, counter={counter}", flush=True)

        encrypted_status = read_notification(stream, 0x0045)
        if len(encrypted_status) != 11:
            raise ValueError("Status must contain eleven bytes")

        status = xor(encrypted_status)
        if status[7:] != struct.pack("<I", zlib.crc32(status[:7])):
            raise ValueError("Invalid status CRC")
        if status[1:3] != struct.pack("<H", counter):
            raise ValueError("Status counter mismatch")
        if status[3:7] != challenge:
            raise ValueError("Status challenge mismatch")
        if status[0] != 0:
            raise ValueError(f"Lock returned status 0x{status[0]:02x}")

        print("Command accepted: verified success status.", flush=True)

parser = argparse.ArgumentParser()
parser.add_argument("--opcode", type=lambda x: int(x, 0), choices=[1, 2],
                    default=1)
args = parser.parse_args()

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 9101))
    server.listen(5)
    print("Listening on TCP port 9101", flush=True)

    while True:
        conn, address = server.accept()
        print("Connection from:", address, flush=True)
        with conn:
            try:
                handle_connection(conn, args.opcode)
            except Exception as exc:
                print("Connection failed:", exc, flush=True)
