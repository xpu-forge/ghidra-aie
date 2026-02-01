"""Tests for the decode_coverage script and the opcodes.csv schema."""

import csv
import os
import struct
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
OPCODES_CSV = REPO_ROOT / "docs" / "opcodes.csv"

sys.path.insert(0, str(SCRIPTS_DIR))
from decode_coverage import (  # noqa: E402
    BUNDLE_SIZE,
    analyze_file,
    load_opcode_table,
    walk_bundles,
)


class TestOpcodeTable:
    def test_opcodes_csv_loads(self):
        table = load_opcode_table(str(OPCODES_CSV))
        assert table, "opcodes.csv should produce a non-empty table"

    def test_m1_opcodes_present(self):
        table = load_opcode_table(str(OPCODES_CSV))
        # M1 family
        assert 0x00 in table  # NOPS
        assert 0x10 in table  # MOVS Rd, Rs
        assert 0x11 in table  # MOVS Rd, #imm
        assert 0x40 in table  # EVENT
        assert 0x41 in table  # DONE
        # Flow ops are synthesized at 0xC0..0xCF
        assert 0xC0 in table  # J
        assert 0xCF in table  # RET

    def test_m2_opcodes_present(self):
        """M2 family: M-slot loads / stores (AM009 AGU)."""
        table = load_opcode_table(str(OPCODES_CSV))
        # Memory ops are synthesized at 0xD0..0xDF via 0xD0 | ctl_op
        assert 0xD4 in table  # LDA
        assert 0xD5 in table  # LDB
        assert 0xD6 in table  # STA
        assert 0xD7 in table  # STB
        assert 0xD8 in table  # VLDA
        assert 0xD9 in table  # VSTA
        assert 0xDA in table  # PADD

    def test_csv_columns_match_kit_schema(self):
        """Per PHASE2_KIT.md the columns are hex,decimal,mnemonic,category,operands,description,source."""
        with open(OPCODES_CSV, newline="") as f:
            reader = csv.reader(f)
            header = next(reader)
        assert header == [
            "hex",
            "decimal",
            "mnemonic",
            "category",
            "operands",
            "description",
            "source",
        ]


class TestBundleWalker:
    def test_walk_empty(self):
        assert list(walk_bundles(b"")) == []

    def test_walk_one_nops_bundle(self):
        # All zero bundle: NOPS (s_op=0, s_format=0)
        data = b"\x00" * BUNDLE_SIZE
        bundles = list(walk_bundles(data))
        assert len(bundles) == 1
        off, s_op, s_format, ctl_op = bundles[0]
        assert off == 0
        assert s_op == 0
        assert s_format == 0
        assert ctl_op == 0

    def test_walk_flow_bundle(self):
        # s_format=1, ctl_op=0 (J)
        tok0 = (1 << 28)  # s_format=1
        tok3 = (0x0 << 24)  # ctl_op=J
        data = struct.pack("<IIII", tok0, 0, 0, tok3)
        bundles = list(walk_bundles(data))
        assert len(bundles) == 1
        _off, s_op, s_format, ctl_op = bundles[0]
        assert s_format == 1
        assert ctl_op == 0x0

    def test_walk_ignores_trailing_partial(self):
        data = b"\x00" * (BUNDLE_SIZE + 3)
        assert len(list(walk_bundles(data))) == 1

    def test_walk_memory_bundle(self):
        """A memory-format bundle (s_format=2) with ctl_op=0x4 (LDA)."""
        tok0 = (2 << 28)  # s_format=2
        tok3 = (0x4 << 24)  # ctl_op=LDA
        data = struct.pack("<IIII", tok0, 0, 0, tok3)
        bundles = list(walk_bundles(data))
        assert len(bundles) == 1
        _off, _s_op, s_format, ctl_op = bundles[0]
        assert s_format == 2
        assert ctl_op == 0x4


class TestAnalyzeFile:
    @pytest.fixture
    def opcode_table(self):
        return load_opcode_table(str(OPCODES_CSV))

    def test_analyze_nops_bundle(self, tmp_path, opcode_table):
        """A single NOPS bundle is decoded."""
        bundle = b"\x00" * BUNDLE_SIZE
        p = tmp_path / "single_nops.bin"
        p.write_bytes(bundle)
        result = analyze_file(str(p), opcode_table)
        assert result is not None
        _name, total, decoded, unknown = result
        assert total == 1
        assert decoded == 1
        assert not unknown

    def test_analyze_unknown_bundle(self, tmp_path, opcode_table):
        """An S-slot opcode not in the table is reported as unknown."""
        # s_op=0x7F (not in table), s_format=0
        tok0 = 0x7F
        data = struct.pack("<IIII", tok0, 0, 0, 0)
        p = tmp_path / "unknown.bin"
        p.write_bytes(data)
        result = analyze_file(str(p), opcode_table)
        assert result is not None
        _name, total, decoded, unknown = result
        assert total == 1
        assert decoded == 0
        assert unknown

    def test_analyze_lda_bundle(self, tmp_path, opcode_table):
        """A memory-format bundle with ctl_op=0x4 (LDA) is decoded as M2."""
        tok0 = (2 << 28)  # s_format=2
        tok3 = (0x4 << 24)  # ctl_op=LDA
        data = struct.pack("<IIII", tok0, 0, 0, tok3)
        p = tmp_path / "lda.bin"
        p.write_bytes(data)
        result = analyze_file(str(p), opcode_table)
        assert result is not None
        _name, total, decoded, unknown = result
        assert total == 1
        assert decoded == 1
        assert not unknown
