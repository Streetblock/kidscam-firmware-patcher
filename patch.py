#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Apply three microSD fixes to a verified SBY-P142-H9-251211 SPI dump."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import stat
import sys

SIZE = 4 * 1024 * 1024
SOURCE_SHA256 = "d9dfe9f667a07fc69e3347043140613ac5cf04b26126de07a312a417a5adab03"
TARGET_SHA256 = "378241aab450e40d62e20e174d1d9db29221a96085b31d885f1dba5ddeb4d3f4"

# Absolute SPI file offsets and only the changed bytes of the new code.
# Gaps stay exactly as supplied by the user. No original byte patterns.
EDITS = (
    # Round up the diagnostic divisor for 512-byte clusters.
    (0x020AD4, "02 4c 84 e2"),
    # Mirror successful FAT writes only for two copies with mirroring enabled.
    # FAT16 and FAT32 use different table lengths and active-FAT semantics.
    (0x07CFA4, "00 00 50 e3 14 10"),
    (0x07CFAC, "0c 20 d1 05 02"),
    (0x07CFB2, "52 03 0c 00 00 1a b2 61 d4 e1 00"),
    (0x07CFBE, "56 e3 03 00 00 1a 24"),
    (0x07CFC6, "d1"),
    (0x07CFC8, "80 00 13 e3 06 00 00 1a 38 60 91 e5 0c 50 94 e5 "
               "06 10 85 e0 d8 00 d4 e1 08 20"),
    (0x07CFE4, "01 30 a0 e3 a7"),
    (0x07CFEB, "eb"),
    # Use direct I/O when a 64-sector cache block could cross a boundary
    # of the first FAT and overwrite FSInfo or the start of the second FAT.
    (0x086EE5, "00 9b"),
    (0x086EE8, "14 10"),
    (0x086EEC, "01"),
    (0x086EEE, "80 e1 3f 00 10 e3 03 60 c7 15"),
    (0x086F04, "f6 ff ff ea"),
)


def read_image(path):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size != SIZE:
        raise ValueError("Expected a regular 4 MiB SPI dump (4194304 bytes).")
    with path.open("rb") as stream:
        data = stream.read(SIZE + 1)
    if len(data) != SIZE:
        raise ValueError("Image size changed while reading.")
    return data


def apply_fixes(data):
    digest = sha256(data).hexdigest()
    if digest == TARGET_SHA256:
        raise ValueError("This image is already patched.")
    if len(data) != SIZE or digest != SOURCE_SHA256:
        raise ValueError(f"Unsupported image (SHA-256 {digest}).")
    result = bytearray(data)
    for offset, hex_bytes in EDITS:
        replacement = bytes.fromhex(hex_bytes)
        result[offset:offset + len(replacement)] = replacement
    if len(result) != SIZE or sha256(result).hexdigest() != TARGET_SHA256:
        raise ValueError("Patch verification failed. No file was written.")
    return result


def write_new(path, data):
    # Exclusive creation protects existing files, including links to the input.
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if read_image(path) != data:
            raise OSError("Output verification failed.")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="local 4 MiB SPI image")
    parser.add_argument("output", nargs="?", type=Path, help="new file for the patched image")
    parser.add_argument("--check", action="store_true", help="identify an image without writing")
    args = parser.parse_args(argv)
    if args.check and args.output is not None:
        parser.error("--check takes only the input path")
    if not args.check and args.output is None:
        parser.error("provide a new output path or use --check")
    try:
        source = read_image(args.input)
        if args.check:
            digest = sha256(source).hexdigest()
            if digest == SOURCE_SHA256:
                print(f"Supported original image  {digest}")
            elif digest == TARGET_SHA256:
                print(f"Verified patched image  {digest}")
            else:
                raise ValueError(f"Unsupported image (SHA-256 {digest}).")
        else:
            result = apply_fixes(source)
            write_new(args.output, result)
            print(f"Wrote and verified {args.output}")
            print(f"SHA-256  {TARGET_SHA256}")
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
