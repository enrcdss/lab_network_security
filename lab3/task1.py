from pathlib import Path
import re

BASE = Path(__file__).resolve().parent


def read_hex(filename):
    text = (BASE / filename).read_text().strip()
    text = re.sub(r"[\s:]", "", text)
    return bytes.fromhex(text)


data_before = read_hex("packet211.txt")
data_after = read_hex("packet379.txt")
form = (BASE / "expense-form (1).txt").read_bytes()

print("Copied data lengths:", len(data_before), len(data_after))
print("Expense form length:", len(form))

c1 = data_before[:-8]
c2 = data_after[:-8]

difference = bytes(a ^ b for a, b in zip(c1, c2))

found = False

for offset in range(48, len(difference)):
    size = min(len(form), len(difference) - offset)

    recovered = bytes(
        difference[offset + i] ^ form[i]
        for i in range(size)
    )

    if offset == 48:
        print("\nRecovered text with form starting at offset 48:")
        print(recovered.decode("utf-8", errors="replace"))

    match = re.search(rb"netsec\{[^{}\r\n]{1,200}\}", recovered)

    if match:
        print("\nCandidate form offset:", offset)
        print("Recovered text:")
        print(recovered.decode("utf-8", errors="replace"))
        print("\nFLAG:", match.group().decode("ascii", errors="replace"))
        found = True
        break

if not found:
    print(
        "\nNo complete flag found. Check the copied byte ranges "
        "and the alignment of the expense form."
    )
