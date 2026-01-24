#!/usr/bin/env python3
"""Analyze opcode frequency distribution across AIE bundle dumps.

Walks all .bin files in a directory, extracts S-slot and CTL-slot
opcodes from 16-byte VLIW bundles, and reports a frequency table.

Usage:
    python3 opcode_frequency.py [tests/corpus/]
    python3 opcode_frequency.py --csv
    python3 opcode_frequency.py --top 30
"""

import argparse
import csv
import os
import struct
import sys
from collections import Counter

BUNDLE_SIZE = 16


def load_opcode_names(project_dir):
    names = {}
    csv_path = os.path.join(project_dir, "docs", "opcodes.csv")
    if not os.path.exists(csv_path):
        return names
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                opc = int(row["hex"], 16)
                names[opc] = row["mnemonic"]
            except (ValueError, KeyError):
                continue
    return names


def extract_opcodes(data):
    """Yield synthetic opcodes (S-slot byte, or 0xC0|ctl_op for flow)."""
    n = len(data) - (len(data) % BUNDLE_SIZE)
    for off in range(0, n, BUNDLE_SIZE):
        tok0 = struct.unpack_from("<I", data, off)[0]
        tok3 = struct.unpack_from("<I", data, off + 12)[0]
        s_op = tok0 & 0xFF
        s_format = (tok0 >> 28) & 0xF
        ctl_op = (tok3 >> 24) & 0xF
        if s_format == 0:
            yield s_op
        elif s_format == 1:
            yield 0xC0 | ctl_op
        else:
            yield 0xFF  # unknown format bucket


def main():
    parser = argparse.ArgumentParser(
        description="Analyze opcode frequency in AIE bundle dumps."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default="tests/corpus",
        help="Directory containing .bin bundles (default: tests/corpus)",
    )
    parser.add_argument("--csv", action="store_true", help="Output as CSV")
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="Show top N most common opcodes (default: 20)",
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)
    opcode_names = load_opcode_names(project_dir)

    search_dir = args.directory
    if not os.path.isabs(search_dir):
        search_dir = os.path.join(project_dir, search_dir)
    if not os.path.isdir(search_dir):
        print(f"Error: directory not found: {search_dir}", file=sys.stderr)
        sys.exit(1)

    bin_files = sorted(f for f in os.listdir(search_dir) if f.endswith(".bin"))
    if not bin_files:
        print(f"No .bin files found in {search_dir}", file=sys.stderr)
        sys.exit(0)

    overall = Counter()
    file_count = 0
    for fname in bin_files:
        try:
            with open(os.path.join(search_dir, fname), "rb") as f:
                data = f.read()
        except OSError:
            continue
        opcodes = list(extract_opcodes(data))
        if not opcodes:
            continue
        file_count += 1
        overall.update(opcodes)

    if args.csv:
        writer = csv.writer(sys.stdout)
        writer.writerow(["opcode_hex", "mnemonic", "count", "percentage"])
        total = sum(overall.values())
        for opc, count in overall.most_common():
            name = opcode_names.get(opc, "???")
            pct = 100.0 * count / total if total else 0
            writer.writerow([f"0x{opc:02X}", name, count, f"{pct:.2f}"])
        return

    total = sum(overall.values())
    print("AIE Opcode Frequency Report")
    print(f"  Files analyzed: {file_count}")
    print(f"  Total bundles : {total}")
    print(f"  Unique opcodes: {len(overall)}")
    print()
    print(f"Top {args.top} opcodes:")
    print(f"  {'Opcode':<8s} {'Mnemonic':<10s} {'Count':>8s} {'Pct':>7s}")
    print(f"  {'-' * 36}")
    for opc, count in overall.most_common(args.top):
        name = opcode_names.get(opc, "???")
        pct = 100.0 * count / total if total else 0
        print(f"  0x{opc:02X}     {name:<10s} {count:>8d} {pct:>6.1f}%")


if __name__ == "__main__":
    main()
