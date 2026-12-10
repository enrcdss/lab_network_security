import socket

HOST = "10.8.0.55"
PORT = 9001


with socket.create_connection((HOST, PORT)) as client:
    with client.makefile("rb") as responses:

        client.sendall(b"PING\nECHO ciao mondo\nGET\n")

        for expected in (b"PONG\n", b"ciao mondo\n", b"ERR\n"):
            received = responses.readline()
            assert received == expected, (expected, received)

        print("Test 1 OK: più comandi inviati insieme")

        client.sendall(b"PI")

        client.settimeout(0.5)

        try:
            unexpected = client.recv(1)
        except socket.timeout:
            print("Test 2 OK: nessuna risposta al comando incompleto")
        else:
            raise AssertionError(
                f"Risposta o chiusura inattesa: {unexpected!r}"
            )
        finally:
            client.settimeout(None)

        client.sendall(b"NG\nECHO ci")
        assert responses.readline() == b"PONG\n"

        client.sendall(b"ao\n")
        assert responses.readline() == b"ciao\n"

        print("Test 3 OK: comandi completati in invii successivi")
