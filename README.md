<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-aie

A Ghidra processor module for disassembling AMD Xilinx Versal AI Engine
(AIE / AIE-ML / AIE-2) tile binaries.

**Status: Phase 2 complete — M1 (S-slot scalar control + CTL-slot flow
ops) is wired against AM009 mnemonics; the SLEIGH module compiles cleanly
under Ghidra 12.0.4.** Operand bit-fields below the mnemonic level are
flagged `# TODO: AM009 verify` and require cross-checking against a
target Vitis release with `xchessdis`.

| Generation | Codename            | Variant ID            | Notes                                                              |
|------------|---------------------|-----------------------|--------------------------------------------------------------------|
| AIE-1      | Versal ACAP         | `AIE:LE:32:AIE1`      | Original ACAP tile; 512-bit vectors; INT16/INT32/FP32 scalar       |
| AIE-ML     | Versal AI Edge      | `AIE:LE:32:AIEML`     | 1024-bit vectors; INT8/BF16 MAC paths added                        |
| AIE-2      | Ryzen AI / NPU      | `AIE:LE:32:AIE2`      | 1024-bit vectors; full FP32 MAC; deeper accumulators               |

All variants are 32-bit, little-endian, VLIW.

## M1 deliverable (this phase)

The M1 family covers the S-slot scalar control + data-movement plus the
CTL-slot flow ops:

| Mnemonic | Slot | Description |
|----------|------|-------------|
| `NOPS`              | S   | scalar slot no-op |
| `MOVS Rd, Rs`       | S   | register-to-register copy |
| `MOVS Rd, #imm`     | S   | load 12-bit sign-extended immediate |
| `EVENT #imm`        | S   | raise architectural event |
| `DONE`              | S   | signal tile-program completion |
| `J target`          | CTL | unconditional PC-relative jump |
| `JL target`         | CTL | jump-and-link (call) |
| `JZ Rcond, target`  | CTL | branch if Rcond == 0 |
| `JNZ Rcond, target` | CTL | branch if Rcond != 0 |
| `RET`               | CTL | return (pc = lr) |

See [docs/ENCODING.md](docs/ENCODING.md) for bit-level encoding and
[docs/opcodes.csv](docs/opcodes.csv) for the machine-readable table.

## VLIW bundle layout

Each program-memory line is a **128-bit (16-byte) VLIW bundle** issued
in one cycle across multiple functional-unit slots (per AM009):

- **S**     scalar ALU / control flow (M1 — this phase)
- **M**     scalar MUL / MAC (M4 — future)
- **V**     vector / SIMD MAC (M3 — future)
- **A, B**  two load AGUs — LDA / LDB (M2 — future)
- **C**     store AGU — STA (M2 — future)
- **CTL**   control / branch (M1 — this phase)

Idle slots emit documented per-slot no-ops. The bundle is described to
SLEIGH as four 32-bit tokens (`tok0`..`tok3`) chained with `;` so each
constructor advances the full 16 bytes.

## What's here

```
ghidra-aie/
├── data/languages/             # SLEIGH module
│   ├── aie.ldefs               # variant registry (AIE-1 / AIE-ML / AIE-2)
│   ├── aie.pspec               # processor spec
│   ├── aie.cspec               # compiler spec (placeholder ABI)
│   ├── aie_base.sinc           # shared address spaces, regs, pcodeops, tokens
│   ├── aie_scalar.sinc         # M1: S-slot SOP sub-table
│   ├── aie_alu.sinc            # M4 scaffold (S-slot arithmetic)
│   ├── aie_flow.sinc           # M1: CTL-slot J/JL/JZ/JNZ/RET
│   ├── aie_memory.sinc         # M2 scaffold (LDA/LDB/STA)
│   ├── aie_vector.sinc         # M3 scaffold (V slot)
│   ├── aie_float.sinc          # M3 scaffold (FP32/BF16 vector MAC)
│   ├── aie_misc.sinc           # M2+ scaffold (locks, stream, cascade)
│   ├── aie_aie1.slaspec        # AIE-1 shell — @includes all topic files
│   ├── aie_aieml.slaspec       # AIE-ML shell
│   └── aie_aie2.slaspec        # AIE-2 shell
├── docs/
│   ├── ENCODING.md             # bit-layout reference
│   ├── opcodes.csv             # machine-readable opcode table
│   ├── REFERENCES.md           # primary sources + citation keys
│   ├── RISK_ASSESSMENT.md
│   ├── STIG_CHECKLIST.md
│   └── SUPPLY_CHAIN.md
├── scripts/
│   ├── AnalyzeAIE.java         # orchestrator (force-disasm + dump unknown)
│   ├── DumpUnknown.java        # collect undecoded bundles to /tmp
│   ├── DisassembleAll.java     # force-disasm at 16-byte boundaries
│   ├── DisassembleEntry.java   # disasm from symbol-table entries
│   ├── DecompToFile.java       # batch decompile to /tmp
│   ├── DecompileTest.java      # quick disasm + decomp sanity print
│   ├── PrintDisassembly.java   # listing dump
│   ├── decode_coverage.py      # per-bundle decode-rate measurement
│   ├── opcode_frequency.py     # opcode frequency analysis
│   ├── validate_sleigh.sh      # one-shot sleigh validator
│   ├── ci_test.sh              # CI wrapper
│   └── generate_sbom.py        # CycloneDX SBOM generator
├── src/main/java/aie/
│   ├── AieAnalyzer.java        # tags MAC-bundle runs (placeholder)
│   └── AieLoader.java          # placeholder raw loader
├── tests/
│   ├── conftest.py             # pytest fixtures
│   ├── test_sleigh_compile.py  # asserts sleigh -a returns 0
│   ├── test_decode_coverage.py # decode_coverage.py + opcodes.csv tests
│   └── corpus/                 # AIE .bin regression dumps (empty in M1)
├── PLAN.md                     # M1..M5 milestone roadmap
├── DEVELOPMENT.md
├── README.md
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## Why AIE is the rare well-documented accelerator

Most ML accelerator ISAs are closed (TPU, Tenstorrent earlier revisions,
Apple ANE, Intel Habana, etc.). AMD/Xilinx ships full AIE documentation
because AIE tiles are programmable user-visible compute resources on
Versal ACAPs — they're meant to be targeted by customer code via the
Vitis toolchain, not just by an opaque driver. Concretely:

- **AM009** — Versal AI Engine Architecture Manual. Covers tile
  pipeline, register file, VLIW slot layout, memory hierarchy,
  AXI-Stream interconnect, locks/events.
- **UG1076** — Vitis Unified Software Platform: AI Engine Tools.
  Describes the C/C++ programming model, intrinsic functions, and most
  of the named instruction mnemonics our SLEIGH file carries.
- **UG1079** — Versal AI Engine Programming Guide.

See [docs/REFERENCES.md](docs/REFERENCES.md) for the full citation list.

## Building

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-aie.zip`. Install via
**File → Install Extensions** in Ghidra.

### Verify SLEIGH compilation

```bash
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
# expect: '3 languages successfully compiled'
```

### Run the test suite

```bash
python3 -m pytest tests/ -q
```

## How to contribute

Follow the iteration playbook in [DEVELOPMENT.md](DEVELOPMENT.md). Short
version:

1. Pick an unknown bundle from `DumpUnknown.java` output.
2. Run `xchessdis` (or stare at AM009 + `Xilinx/mlir-aie`) to identify it.
3. Add a constructor to the appropriate topic `.sinc` file.
4. Update `docs/opcodes.csv`.
5. `sleigh -a data/languages` must remain clean.
6. Drop a regression sample in `tests/corpus/`.

## Related repositories

- [ghidra-cuda](https://github.com/xpu-forge/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/xpu-forge/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/xpu-forge/ghidra-intelgpu) — Intel Gen9–Xe2
- [ghidra-applegpu](https://github.com/xpu-forge/ghidra-applegpu) — Apple AGX
- [ghidra-tpu](https://github.com/xpu-forge/ghidra-tpu) — Google TPU
- [ghidra-ane](https://github.com/xpu-forge/ghidra-ane) — Apple Neural Engine

## Licence

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

Free for academic, personal, and open-source use: use it, modify it, and
redistribute it, provided you release your changes under the same licence.
This includes running it as a network service — the AGPL's section 13 applies.

If you cannot or do not wish to comply with the AGPL — for example, to use
this module inside a proprietary product — a separate commercial licence is
available. Contact the copyright holder at cwright7101@gmail.com or via
https://github.com/cwright7101.

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Note that
contributors are asked to grant an additional licensing right so that the
commercial option above can continue to be offered.
