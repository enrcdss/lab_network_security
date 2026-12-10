import socket
import threading

HOST = "10.8.0.55"
PORT = 9001

store = {}
store_lock = threading.Lock()


def handle_command(line):
    if line == "PING":
        return "PONG"

    if line.startswith("ECHO "):
        return line[5:]

    if line.startswith("SET "):
        parts = line.split(" ", 2)

        if len(parts) != 3 or parts[1] == "" or parts[2] == "":
            return "ERR"

        key = parts[1]
        value = parts[2]

        with store_lock:
            store[key] = value

        return "OK"

    if line.startswith("GET "):
        key = line[4:]

        if key == "" or " " in key:
            return "ERR"

        with store_lock:
            return store.get(key, "NOT_FOUND")

    return "ERR"


def handle_client(conn, addr):
    print(f"Client connesso: {addr}")
    buffer = b""

    with conn:
        try:
            while True:
                data = conn.recv(4096)

                if not data:
                    break

                buffer += data

                while b"\n" in buffer:
                    raw_line, buffer = buffer.split(b"\n", 1)
                    line = raw_line.decode("ascii")
                    response = handle_command(line)
                    conn.sendall((response + "\n").encode("ascii"))

        except OSError as error:
            print(f"Errore di connessione con {addr}: {error}")

    print(f"Client disconnesso: {addr}")


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()

    print(f"In ascolto su {HOST}:{PORT}")

    while True:
        conn, addr = server.accept()

        thread = threading.Thread(
            target=handle_client,
            args=(conn, addr),
            daemon=True,
        )
        thread.start()
