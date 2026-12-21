import os

# Byte tables, built once per run (256 entries each, negligible).
# NZ: nonzero byte -> 0xFF, zero -> 0.  Turns a bytewise XOR diff into a mask.
NZ = b"\x00" + b"\xff" * 255
# MARK: run count at a run-end position -> output slot byte.
#   0 (not a run end) -> 0, deleted later
#   1..9   -> the digit character itself
#   10..15 -> count + 120, a marker byte (never a letter or digit)
#   16     -> 255, marker for a run of at least 16 (exact length patched in)
MARK = b"\x00123456789" + bytes(range(130, 136)) + b"\xff" + b"\x00" * 239


def encode(data):
    n = len(data)
    if n == 0:
        return b""
    if n == 1:
        return data + b"1"

    # Treat the whole line as one big integer: byte i is a lane.
    # diff lane i = data[i] ^ data[i-1] (lane 0 = data[0]), so a zero lane
    # after lane 0 marks a letter equal to its predecessor.
    x = int.from_bytes(data)
    diff = (x ^ (x >> 8)).to_bytes(n)
    if diff.find(0, 1) < 0:
        # No equal neighbours: every run has length 1, interleave with '1'.
        out = bytearray(2 * n)
        out[0::2] = data
        out[1::2] = b"1" * n
        return bytes(out)
    if diff[1] == 0 and diff[-1] == 0 and diff[n // 2] == 0 and diff[n // 4] == 0 \
            and diff[3 * n // 4] == 0 and diff[n // 8] == 0 \
            and data == data[:1] * n:
        # One run for the whole line.  The sampled zero diff lanes are only
        # a cheap gate; the repeat comparison is the exact check, and a
        # single run always passes the gate.
        return data[:1] + str(n).encode()

    # 0xFF at run starts, 0 elsewhere.
    start_mask = int.from_bytes(diff.translate(NZ))
    ones = int.from_bytes(b"\x01" * n)
    eq_mask = (ones * 255) ^ start_mask  # 0xFF where data[i] == data[i-1]

    # Letter at run starts, 0 elsewhere.
    letters = (x & start_mask).to_bytes(n)
    # 0xFF at run ends: start_mask shifted one lane later, plus the last lane.
    end_mask = (start_mask << 8) | 255

    # Trailing run length per lane, by doubling.  Invariant before step k:
    # c lane = min(k, trailing run length), m lane = 0xFF iff run length > k.
    # Lane sums stay <= 16, so plain integer addition never carries between
    # lanes.  Counts cap at 16; longer runs are patched below, so the k = 8
    # step is the last one needed however long the longest run is.
    c = ones
    m = eq_mask
    k = 1
    big = False
    while m:
        c += (c >> (8 * k)) & m
        if k == 8:
            big = True  # some run is longer than 8, counts may need markers
            break
        m &= m >> (8 * k)
        k *= 2

    # Count at run ends only, mapped to digit/marker slot bytes.
    counts = (c & end_mask).to_bytes(n)
    slots = counts.translate(MARK)

    # Interleave [letter-or-0][digit-or-marker-or-0] per position and
    # delete the zeros: what remains is letter, count, letter, count...
    out = bytearray(2 * n)
    out[0::2] = letters
    out[1::2] = slots
    res = out.translate(None, b"\x00")

    if big:
        # Marker bytes are the only bytes in res
        # that are neither letters nor digits; find which ones occur.
        markers = set(res.translate(None, b"abcdefghijklmnopqrstuvwxyz0123456789"))
        long_lengths = None
        if 255 in markers:
            markers.discard(255)
            # Exact lengths of runs >= 16, in order: each ends where the
            # capped count is 16 and starts at the previous run start.
            mask_bytes = start_mask.to_bytes(n)
            long_lengths = []
            pos = 0
            while True:
                end = counts.find(16, pos)
                if end < 0:
                    break
                start = mask_bytes.rfind(255, 0, end + 1)
                long_lengths.append(str(end - start + 1).encode())
                pos = end + 1
        for marker in markers:
            res = res.replace(bytes((marker,)), str(marker - 120).encode())
        if long_lengths is not None:
            parts = res.split(b"\xff")
            joined = []
            for part, digits in zip(parts, long_lengths):
                joined.append(part)
                joined.append(digits)
            joined.append(parts[-1])
            res = b"".join(joined)
    return res


def main():
    inp = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(inp)[0]
    fd = os.open(inp + "/" + name, os.O_RDONLY)
    data = os.read(fd, 1000001)
    if len(data) == 1000001:
        chunks = [data]
        while True:
            chunk = os.read(fd, 1000001)
            if not chunk:
                break
            chunks.append(chunk)
        data = b"".join(chunks)
    os.close(fd)
    # Strip the line end (LF, CR LF, or none) so it is never encoded.
    if data.endswith(b"\n"):
        data = data[:-1]
        if data.endswith(b"\r"):
            data = data[:-1]
    elif data.endswith(b"\r"):
        data = data[:-1]

    result = encode(data) + b"\n"
    stem = name[:-3] if name.endswith(".in") else name
    fd = os.open(out + "/" + stem + ".out", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    view = memoryview(result)
    while view:
        view = view[os.write(fd, view):]
    os.close(fd)


main()
