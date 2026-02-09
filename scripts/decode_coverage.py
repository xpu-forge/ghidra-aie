#!/usr/bin/env python3
"""Track decode coverage of AIE VLIW bundles.

Walks raw .bin files (AIE tile program memory dumps), reads each 16-byte
VLIW bundle, extracts the S-slot opcode + bundle format and checks
whether the (format, opcode) pair is known to ``docs/opcodes.csv``.

Usage:
    python3 decode_coverage.py [tests/corpus/]
    python3 decode_coverage.py --csv-output
"""

import argparse
import csv
import os
import struct
import sys

BUNDLE_SIZE = 16  # AIE bundle is fixed at 128 bits


def load_opcode_table(csv_path):
    """Load known opcodes from docs/opcodes.csv."""
    opcodes = {}
    if not os.path.exists(csv_path):
        return opcodes
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                opc = int(row["hex"], 16)
                opcodes[opc] = row["mnemonic"]
            except (ValueError, KeyError):
                continue
    return opcodes


def walk_bundles(data):
    """Yield (offset, s_op, s_format, ctl_op) for each 16-byte bundle."""
    n = len(data) - (len(data) % BUNDLE_SIZE)
    for off in range(0, n, BUNDLE_SIZE):
        tok0 = struct.unpack_from("<I", data, off)[0]
        tok3 = struct.unpack_from("<I", data, off + 12)[0]
        s_op = tok0 & 0xFF
        s_format = (tok0 >> 28) & 0xF
        ctl_op = (tok3 >> 24) & 0xF
        yield off, s_op, s_format, ctl_op


def vop_from_bundle(data, off):
    """Return v_op (8 bits) for a complex-bundle (s_format=3) at offset off.

    The V-slot opcode lives in tok1 bits [0,7].  Callers must already have
    confirmed s_format == 3 and cx_slot == 0 before consulting this.
    """
    tok1 = struct.unpack_from("<I", data, off + 4)[0]
    return tok1 & 0xFF


def analyze_file(filepath, opcode_table):
    """Return (name, total, decoded, unknown_opcodes)."""
    try:
        with open(filepath, "rb") as f:
            data = f.read()
    except OSError:
        return None

    total = 0
    decoded = 0
    unknown = set()

    for off, s_op, s_format, ctl_op in walk_bundles(data):
        total += 1
        if s_format == 0:
            key = s_op
            if key in opcode_table:
                decoded += 1
            else:
                unknown.add(("scalar", s_op))
        elif s_format == 1:
            # Synthesize a flow-key: 0xC0 + ctl_op so flow ops live in the
            # 0xC0..0xCF range of opcodes.csv (no overlap with S-slot).
            key = 0xC0 | ctl_op
            if key in opcode_table:
                decoded += 1
            else:
                unknown.add(("flow", ctl_op))
        elif s_format == 2:
            # M2: memory-bundle format. ctl_op[3:0] selects the live AGU
            # slot (LDA=0x4, LDB=0x5, STA=0x6, STB=0x7, VLDA=0x8, VSTA=0x9,
            # PADD=0xA). Synthesize a memory-key: 0xD0 + ctl_op so memory
            # ops live in the 0xD0..0xDF range of opcodes.csv.
            key = 0xD0 | ctl_op
            if key in opcode_table:
                decoded += 1
            else:
                unknown.add(("memory", ctl_op))
        elif s_format == 3:
            # M3: complex-bundle format. cx_slot (== ctl_op) selects
            # which sub-slot is live; cx_slot=0 is the V-slot vector ALU
            # (M3, this file).  cx_slot=1/2/3 are reserved for the
            # A/B/C-MAC sub-slots (M4).  Synthesize a vector-key:
            # 0xE00 + v_op for cx_slot=0 so vector ops live in the
            # 0xE00..0xEFF range of opcodes.csv.
            if ctl_op == 0:
                v_op = vop_from_bundle(data, off)
                key = 0xE00 | v_op
                if key in opcode_table:
                    decoded += 1
                else:
                    unknown.add(("vector", v_op))
            else:
                # cx_slot=1/2/3 -> A/B/C MAC (M4, not yet decoded).
                unknown.add(("mac_slot", ctl_op))
        else:
            unknown.add(("fmt", s_format))

    return (os.path.basename(filepath), total, decoded, unknown)


def main():
    parser = argparse.ArgumentParser(
        description="Track decode coverage of AIE VLIW bundle dumps."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default="tests/corpus",
        help="Directory containing raw .bin bundles (default: tests/corpus)",
    )
    parser.add_argument(
        "--csv-output", action="store_true", help="Output results as CSV"
    )
    parser.add_argument(
        "--opcodes",
        default=None,
        help="Path to opcodes.csv (default: docs/opcodes.csv)",
    )
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)

    opcodes_path = args.opcodes or os.path.join(project_dir, "docs", "opcodes.csv")
    opcode_table = load_opcode_table(opcodes_path)
    if not opcode_table:
        print(f"Warning: No opcodes loaded from {opcodes_path}", file=sys.stderr)

    search_dir = args.directory
    if not os.path.isabs(search_dir):
        search_dir = os.path.join(project_dir, search_dir)

    if not os.path.isdir(search_dir):
        print(f"Error: directory not found: {search_dir}", file=sys.stderr)
        sys.exit(1)

    bin_files = sorted(f for f in os.listdir(search_dir) if f.endswith(".bin"))
    if not bin_files:
        print(f"No .bin files found in {search_dir}", file=sys.stderr)
        sys.exit(0)  # not fatal; M1 ships without a corpus

    grand_total = 0
    grand_decoded = 0
    results = []
    for fname in bin_files:
        result = analyze_file(os.path.join(search_dir, fname), opcode_table)
        if result is None:
            continue
        name, total, decoded, unknown = result
        if total == 0:
            continue
        rate = 100.0 * decoded / total
        results.append((name, total, decoded, rate, unknown))
        grand_total += total
        grand_decoded += decoded

    if args.csv_output:
        writer = csv.writer(sys.stdout)
        writer.writerow(["file", "bundles", "decoded", "unknown", "rate_pct"])
        for name, total, decoded, rate, _unknown in results:
            writer.writerow(
                [name, total, decoded, total - decoded, f"{rate:.1f}"]
            )
        if grand_total:
            writer.writerow(
                [
                    "TOTAL",
                    grand_total,
                    grand_decoded,
                    grand_total - grand_decoded,
                    f"{100.0 * grand_decoded / grand_total:.1f}",
                ]
            )
        return

    print("AIE Decode Coverage Report")
    print(f"Opcodes table: {len(opcode_table)} entries from {opcodes_path}")
    print("=" * 72)
    print(f"{'File':<40s} {'Bundle':>7s} {'Known':>6s} {'Unk':>5s} {'Rate':>7s}")
    print("-" * 72)
    for name, total, decoded, rate, _unknown in results:
        unk = total - decoded
        print(f"{name:<40s} {total:>7d} {decoded:>6d} {unk:>5d} {rate:>6.1f}%")
    print("=" * 72)
    if grand_total:
        grand_rate = 100.0 * grand_decoded / grand_total
        print(
            f"{'OVERALL':<40s} {grand_total:>7d} {grand_decoded:>6d} "
            f"{grand_total - grand_decoded:>5d} {grand_rate:>6.1f}%"
        )

    all_unknown = set()
    for _name, _t, _d, _r, unknown in results:
        all_unknown |= unknown
    if all_unknown:
        print("\nUnknown patterns encountered:")
        for kind, value in sorted(all_unknown):
            print(f"  {kind}: 0x{value:02X}")


if __name__ == "__main__":
    main()
