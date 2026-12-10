import struct
import zlib

samples = [
    (0x0216, "480bbe12", "b0b970d31e6110201df1dc",
     "b2b970d31e6110090c6e4b"),
    (0x0217, "20289dc6", "b3b670bb3d42c491f3c1e7",
     "b2b670bb3d42c425f8b641"),
    (0x0218, "12ba47a2", "b0b77089af98a0c9eec888",
     "b2b77089af98a0e0ff571f"),
    (0x0219, "da1647e3", "b3b470410398e11195f45d",
     "b2b470410398e1a59e83fb"),
    (0x021A, "b38e29c3", "b0b570289bf6c1096b7ed2",
     "b2b570289bf6c1207ae145"),
    (0x021B, "09a212e9", "b3b27092b7cdebb876025a",
     "b2b27092b7cdeb0c7d75fc"),
    (0x021C, "ecf73848", "b0b37077e2e74a87bddae5",
     "b2b37077e2e74aaeac4572"),
]

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def plaintext(opcode, counter, challenge):
    body = bytes([opcode]) + struct.pack("<H", counter) + challenge
    return body + struct.pack("<I", zlib.crc32(body))

matches = 0

for increment in (0, 1):
    keys = [
        xor(
            bytes.fromhex(status),
            plaintext(0, counter + increment, bytes.fromhex(challenge)),
        )
        for counter, challenge, command, status in samples
    ]

    if len(set(keys)) != 1:
        continue

    key = keys[0]
    decoded = []

    for counter, challenge, command, status in samples:
        frame = xor(bytes.fromhex(command), key)
        expected = plaintext(
            frame[0], counter + increment, bytes.fromhex(challenge)
        )
        if frame != expected:
            break
        decoded.append((frame[0], counter + increment))
    else:
        matches += 1
        print("KEY =", key.hex())
        print("Counter increment =", increment)
        print("Layout: opcode[1] | counter LE[2] | challenge[4] | CRC32 LE[4]")
        for opcode, counter in decoded:
            print(f"Command opcode=0x{opcode:02x}, counter={counter}")
        print("Next unused counter =", decoded[-1][1] + 1)
        print("All seven commands and statuses verified.")

if matches != 1:
    raise SystemExit(f"Expected one verified layout; found {matches}")
