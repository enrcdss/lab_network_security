import socket

HOST = "10.8.0.55"
PORT = 9001


def check(client, responses, command, expected):
    client.sendall((command + "\n").encode("ascii"))

    received = responses.readline().decode("ascii")
    assert received == expected + "\n", (
        f"Comando: {command!r}; "
        f"atteso: {expected + chr(10)!r}; "
        f"ricevuto: {received!r}"
    )

    print(f"OK: {command!r} → {expected!r}")

with socket.create_connection((HOST, PORT), timeout=3) as client:
    with client.makefile("rb") as responses:
        check(client, responses, "ECHO  ciao  ", " ciao  ")
        check(client, responses, "SET frase ciao  mondo  ", "OK")
        check(client, responses, "GET frase", "ciao  mondo  ")
        check(client, responses, "SET frase", "ERR")
        check(client, responses, "GET frase", "ciao  mondo  ")

with socket.create_connection((HOST, PORT), timeout=3) as client:
    with client.makefile("rb") as responses:
        check(client, responses, "GET frase", "ciao  mondo  ")
