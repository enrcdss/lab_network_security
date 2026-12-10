import argparse
from pathlib import Path
import re
import struct
import uuid

ADV_AA = 0x8E89BED6
LOG_UUID = uuid.UUID('6e400001-b5a3-f393-e0a9-e50e24dc4179')


def packets(path):
    data = path.read_bytes()
    magic = data[:4]
    if magic in (b'\xd4\xc3\xb2\xa1', b'\x4d\x3c\xb2\xa1'):
        endian = '<'
    elif magic in (b'\xa1\xb2\xc3\xd4', b'\xa1\xb2\x3c\x4d'):
        endian = '>'
    else:
        raise ValueError('Expected classic PCAP')
    assert struct.unpack_from(endian + 'I', data, 20)[0] == 256, 'Unexpected link type'
    pos, frame = 24, 0
    while pos < len(data):
        _, _, size, original = struct.unpack_from(endian + 'IIII', data, pos)
        raw = data[pos + 16:pos + 16 + size]
        assert len(raw) == size == original, 'Truncated packet'
        pos += 16 + size
        frame += 1
        aa = int.from_bytes(raw[10:14], 'little')
        length = raw[15] & 0x3f if aa == ADV_AA else raw[15]
        assert len(raw) >= 16 + length + 3, 'Truncated LL payload'
        yield frame, aa, raw[14], raw[16:16 + length]


def att_packets(records, access_address):
    for frame, aa, header, payload in records:
        if aa != access_address or not payload:
            continue
        llid = header & 3
        if llid == 3:
            continue
        assert llid == 2, 'Nonempty LL continuation needs reassembly'
        length, cid = struct.unpack_from('<HH', payload)
        assert len(payload) == length + 4, 'Fragmented L2CAP needs reassembly'
        if cid == 4:
            yield frame, payload[4:]


def solve(path, name, output):
    records = list(packets(path))
    addresses = set()
    for frame, aa, header, payload in records:
        if aa != ADV_AA or header & 15 != 0:
            continue
        offset = 6
        while offset < len(payload):
            size = payload[offset]
            if not size:
                break
            kind = payload[offset + 1]
            value = payload[offset + 2:offset + 1 + size]
            if kind in (8, 9) and value.decode('utf-8', errors='replace') == name:
                addresses.add(payload[:6])
            offset += size + 1
    assert len(addresses) == 1, f'Expected one address for {name}: {addresses}'
    address = addresses.pop()
    connections = []
    for frame, aa, header, payload in records:
        if aa == ADV_AA and header & 15 == 5 and payload[6:12] == address:
            connections.append((frame, int.from_bytes(payload[12:16], 'little')))
    assert len(connections) == 1, 'Expected one connection to the target'
    connect_frame, access_address = connections[0]
    att = list(att_packets(records, access_address))
    handles = set()
    declaration_frame = None
    for frame, message in att:
        if message[0] != 0x09:
            continue
        entry_size = message[1]
        if entry_size != 21:
            continue
        for offset in range(2, len(message), entry_size):
            entry = message[offset:offset + entry_size]
            if entry[5:] == LOG_UUID.bytes[::-1]:
                handles.add(int.from_bytes(entry[3:5], 'little'))
                declaration_frame = frame
    assert len(handles) == 1, f'Expected one Log Data value handle: {handles}'
    handle = handles.pop()
    chunks = {}
    duplicates = 0
    arrival = []
    for frame, message in att:
        if message[0] != 0x1b or int.from_bytes(message[1:3], 'little') != handle:
            continue
        assert len(message) >= 5, f'Missing sequence number at frame {frame}'
        seq = int.from_bytes(message[3:5], 'little')
        chunk = message[5:]
        arrival.append(seq)
        if seq in chunks:
            assert chunks[seq] == chunk, f'Conflicting duplicate sequence {seq}'
            duplicates += 1
        chunks[seq] = chunk
    assert chunks, 'No log notifications found'
    missing = set(range(max(chunks) + 1)) - chunks.keys()
    assert not missing, f'Missing sequences: {sorted(missing)}'
    log = b''.join(chunks[seq] for seq in sorted(chunks))
    text = log.decode('utf-8')
    output.write_bytes(log)
    print(f'Device: {name}')
    print('AdvA: ' + ':'.join(f'{b:02X}' for b in address[::-1]))
    print(f'Connection: 0x{access_address:08X} (frame {connect_frame})')
    print(f'Log Data handle: 0x{handle:04X} (discovery frame {declaration_frame})')
    print(f'Notifications: {len(arrival)}; unique: {len(chunks)}; duplicates: {duplicates}')
    print(f'Sequences: {min(chunks)}..{max(chunks)}; missing: {len(missing)}')
    print(f'First arrivals: {arrival[:12]}')
    print(f'Reconstructed {len(log)} bytes to {output}')
    for line in text.splitlines():
        if re.search(r'flag|\{[^}]+\}', line, re.I):
            print(line)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--name', default='ENV-MeetingRoom')
    parser.add_argument('--output', type=Path, default=Path('meetingroom-log.txt'))
    args = parser.parse_args()
    solve(args.capture, args.name, args.output)
