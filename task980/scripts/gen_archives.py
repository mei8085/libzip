#!/usr/bin/env python3
"""Generate task980 verification archives (stdlib only).

All archives are written into the directory given as argv[1] (or ./data).
Layout helpers emit classic ZIP (no Zip64 needed for the sizes used).
"""
import os
import struct
import sys
import zlib


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def local_header(name: bytes, payload: bytes, method: int = 0,
                 crc: int | None = None, comp_size: int | None = None) -> bytes:
    if method == 0:
        comp = payload
    elif method == 8:
        comp = zlib.compress(payload, 6)[2:-4]  # raw deflate
    else:
        raise ValueError(method)
    if crc is None:
        crc = crc32(payload)
    if comp_size is None:
        comp_size = len(comp)
    return struct.pack(
        "<IHHHHHIIIHH",
        0x04034B50,          # local file header magic
        20,                  # version needed
        0,                   # flags
        method,              # compression method
        0, 0x21,             # mod time/date (fixed)
        crc,
        comp_size,
        len(payload),
        len(name),
        0,                   # extra len
    ) + name + comp


def central_record(name: bytes, offset: int, payload: bytes, method: int = 0,
                   crc: int | None = None, comp_size: int | None = None,
                   uncomp_size: int | None = None,
                   version_madeby: int = 20) -> bytes:
    if method == 0:
        comp = payload
    elif method == 8:
        comp = zlib.compress(payload, 6)[2:-4]
    else:
        raise ValueError(method)
    if crc is None:
        crc = crc32(payload)
    if comp_size is None:
        comp_size = len(comp)
    if uncomp_size is None:
        uncomp_size = len(payload)
    return struct.pack(
        "<IHHHHHHIIIHHHHHII",
        0x02014B50,          # central directory magic
        version_madeby,      # version made by
        20,                  # version needed
        0,                   # flags
        method,
        0, 0x21,             # time/date
        crc,
        comp_size,
        uncomp_size,
        len(name),
        0,                   # extra len
        0,                   # comment len
        0,                   # disk number
        0,                   # internal attrs
        0,                   # external attrs
        offset,
    ) + name


def eocd(nentries: int, cd_offset: int, cd_size: int, comment: bytes = b"") -> bytes:
    return struct.pack(
        "<IHHHHIIH",
        0x06054B50,
        0, 0,
        nentries & 0xFFFF,
        nentries & 0xFFFF,
        cd_size,
        cd_offset,
        len(comment),
    ) + comment


def write_archive(path: str, blobs: list[bytes], entries: list[dict]) -> None:
    """entries: list of dicts with name, offset, payload, method, and optional
    crc/comp_size/uncomp_size overrides. `blobs` is unused placeholder."""
    raise NotImplementedError


def build_sequential_legal(path: str, n: int, method: int = 0,
                           payload_size: int = 64, name_prefix: str = "entry_") -> None:
    """n entries laid out sequentially: local header+data, then central dir."""
    out = bytearray()
    central = []
    for i in range(n):
        name = f"{name_prefix}{i:06d}.txt".encode()
        payload = bytes((i + k) & 0xFF for k in range(payload_size))
        offset = len(out)
        lh = local_header(name, payload, method=method)
        out += lh
        central.append(central_record(name, offset, payload, method=method))
    cd_offset = len(out)
    cd = b"".join(central)
    out += cd
    out += eocd(n, cd_offset, len(cd))
    with open(path, "wb") as f:
        f.write(out)


def build_shared_data_bomb(path: str, n: int, payload: bytes = b"X" * 4096,
                           method: int = 0) -> None:
    """One local header+compressed blob; n central records all point at offset 0
    with identical metadata (the amplification attack)."""
    name = b"shared.txt"
    lh = local_header(name, payload, method=method)
    cd_rec = central_record(name, 0, payload, method=method)
    cd = cd_rec * n
    out = bytearray(lh)
    cd_offset = len(out)
    out += cd
    out += eocd(n, cd_offset, len(cd))
    with open(path, "wb") as f:
        f.write(out)


def build_shared_data_varied_names(path: str, n: int) -> None:
    """Same shared blob, but central names differ from the local name: the
    header mismatch check rejects first (still a rejection)."""
    payload = b"Y" * 1024
    local_name = b"real.txt"
    lh = local_header(local_name, payload)
    cd = b""
    for i in range(n):
        name = f"fake_{i:06d}.txt".encode()
        cd += central_record(name, 0, payload)
    out = bytearray(lh)
    cd_offset = len(out)
    out += cd
    out += eocd(n, cd_offset, len(cd))
    with open(path, "wb") as f:
        f.write(out)


def build_partial_overlap_chain(path: str, n: int) -> None:
    """Entries whose spans overlap by a few bytes (each next local header
    starts inside the previous entry's data region)."""
    entries_data = []
    out = bytearray()
    central = []
    # First entry: big stored payload so we can place the next header inside it.
    name0 = b"e0.txt"
    big = b"Z" * 4096
    off0 = 0
    lh0 = local_header(name0, big)
    out += lh0
    # Place entry 1's local header 100 bytes into entry 0's payload.
    cur = len(lh0) + 100
    out += big[:100]
    for i in range(1, n):
        name = f"e{i}.txt".encode()
        payload = bytes([i & 0xFF]) * 32
        off = cur
        lh = local_header(name, payload)
        # We're emitting sequentially from `cur`; pad nothing: write header here.
        out += lh
        cur += len(lh) + len(payload)
        central.append(central_record(name, off, payload))
    central.insert(0, central_record(name0, off0, big))
    cd_offset = len(out)
    cd = b"".join(central)
    out += cd
    out += eocd(n, cd_offset, len(cd))
    with open(path, "wb") as f:
        f.write(out)


def build_two_group_shared(path: str, per_group: int) -> None:
    """Two distinct shared blobs, each referenced by per_group entries."""
    p1, p2 = b"A" * 512, b"B" * 512
    n = per_group * 2
    lh1 = local_header(b"g1.txt", p1)
    lh2 = local_header(b"g2.txt", p2)
    out = bytearray(lh1)
    off2 = len(out)
    out += lh2
    cd = b""
    for _ in range(per_group):
        cd += central_record(b"g1.txt", 0, p1)
    for _ in range(per_group):
        cd += central_record(b"g2.txt", off2, p2)
    cd_offset = len(out)
    out += cd
    out += eocd(n, cd_offset, len(cd))
    with open(path, "wb") as f:
        f.write(out)


def main() -> None:
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(outdir, exist_ok=True)
    build_sequential_legal(os.path.join(outdir, "legal-60k-stored.zip"), 60000, method=0)
    build_sequential_legal(os.path.join(outdir, "legal-60k-deflate.zip"), 60000, method=8)
    build_sequential_legal(os.path.join(outdir, "legal-100k-stored.zip"), 100000, method=0)
    build_shared_data_bomb(os.path.join(outdir, "shared-60k.zip"), 60000)
    build_shared_data_bomb(os.path.join(outdir, "shared-100k.zip"), 100000, payload=b"Q" * 8192)
    build_shared_data_varied_names(os.path.join(outdir, "shared-60k-varied-names.zip"), 60000)
    build_two_group_shared(os.path.join(outdir, "shared-two-groups.zip"), 30000)
    build_partial_overlap_chain(os.path.join(outdir, "partial-overlap.zip"), 500)
    for fn in sorted(os.listdir(outdir)):
        p = os.path.join(outdir, fn)
        if os.path.isfile(p):
            print(f"{fn:40s} {os.path.getsize(p):>12,d} bytes")


if __name__ == "__main__":
    main()
