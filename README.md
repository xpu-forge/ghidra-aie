# ghidra-aie

A Ghidra processor module for disassembling AMD Xilinx Versal AI Engine
(AIE / AIE-ML / AIE-2) tile binaries.

**Status: early scaffold with documented instruction stubs.** Unlike the
proprietary ML accelerators tackled in this repo's sister projects, the AIE
ISA is *publicly documented* — see [AM009 (Versal AI Engine Architecture
Manual)][am009] and [UG1076 (Vitis Unified Software Platform - AI Engine
Tools)][ug1076]. That means real progress here is bounded by engineering
time rather than RE work, and the SLEIGH spec already carries real
mnemonics (VMAC, VADD, VBROADCAST, LDA, STA, NOPA/NOPB/NOPS/NOPM/NOPV,
J, JL, JZ, JNZ, RET, …). Operand fields and per-format bundle layouts
are tagged TODO until pinned against a target Vitis release.

| Generation | Codename            | Variant ID            | Notes                                                              |
|------------|---------------------|-----------------------|--------------------------------------------------------------------|
| AIE-1      | Versal ACAP         | `AIE:LE:32:AIE1`      | Original ACAP tile; 512-bit vectors; INT16/INT32/FP32 scalar       |
| AIE-ML     | Versal AI Edge      | `AIE:LE:32:AIEML`     | 1024-bit vectors; INT8/BF16 MAC paths added                        |
| AIE-2      | Ryzen AI / NPU      | `AIE:LE:32:AIE2`      | 1024-bit vectors; full FP32 MAC; deeper accumulators               |

All variants are 32-bit, little-endian, VLIW.

## VLIW bundle layout

Each program-memory line is a **128-bit (16-byte) VLIW bundle** issued in
one cycle across multiple functional-unit slots (per AM009):

- **S**     scalar ALU
- **M**     scalar MUL / MAC
- **V**     vector / SIMD MAC (the headline AIE op)
- **A, B**  two load AGUs (LDA / LDB)
- **C**     store AGU (STA / STB / STC)
- **CTRL**  control / branch

Idle slots emit documented per-slot no-ops: `NOPS` (scalar), `NOPM`
(scalar-MUL), `NOPV` (vector), `NOPA` / `NOPB` (loads), `NOPC` (store),
`NOPX` (catch-all). The disassembly output in this module reflects the
AM009 multi-slot syntax, e.g.:

```
SADD ; MUL ; VMAC ; LDA ; LDB ; STA ; J
```

## What's here

```
ghidra-aie/
├── data/languages/             # SLEIGH module
│   ├── aie.ldefs               # variant registry (AIE-1 / AIE-ML / AIE-2)
│   ├── aie.pspec               # processor spec
│   ├── aie.cspec               # compiler spec (placeholder ABI; AIE uses Vitis intrinsics)
│   ├── aie_base.sinc           # shared address spaces, regs, pcodeops
│   ├── aie_aie1.slaspec        # AIE-1 instruction stubs
│   ├── aie_aieml.slaspec       # AIE-ML adds INT8/BF16 vector paths
│   └── aie_aie2.slaspec        # AIE-2 adds FP32 + stream/lock ops
├── src/main/java/aie/
│   ├── AieAnalyzer.java        # tags MAC-bundle runs as "MAC pipeline"
│   └── AieLoader.java          # placeholder raw loader
├── docs/                       # research notes (TBD)
├── scripts/                    # helper scripts (TBD)
├── tests/                      # SLEIGH compile tests (TBD)
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## Why AIE is the rare well-documented accelerator

Most ML accelerator ISAs are closed (TPU, Tenstorrent earlier revisions,
Apple ANE, Intel Habana, etc.). AMD/Xilinx ships full AIE documentation
because AIE tiles are programmable user-visible compute resources on
Versal ACAPs — they're meant to be targeted by customer code via the Vitis
toolchain, not just by an opaque driver. Concretely:

- **AM009** — Versal AI Engine Architecture Manual. Covers tile pipeline,
  register file, VLIW slot layout, memory hierarchy, AXI-Stream
  interconnect, locks/events.
- **UG1076** — Vitis Unified Software Platform: AI Engine Tools. Describes
  the C/C++ programming model, intrinsic functions, and most of the named
  instruction mnemonics our SLEIGH file carries.
- **UG1079** — Versal AI Engine Programming Guide (programming-guide-level
  detail; complements AM009).

This makes ghidra-aie a *deeper* scaffold than its sister repos out of the
gate — we have a real opcode space to populate, not just shape.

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
```

## How to contribute

1. Pick a target Vitis release (e.g. Vitis 2024.x).
2. Build a small AIE kernel; dump the ELF and run `xchesscc -S` to get
   assembly with mnemonics matched to the binary.
3. Pin the bundle-format field positions in `aie_*.slaspec` — replace the
   `# TODO: real opcode` markers with the real bit ranges.
4. Refine `AieAnalyzer` to look at pcode ops rather than mnemonic text.
5. Add SLEIGH compile tests under `tests/`.

## Related repositories

- [ghidra-cuda](https://github.com/cwright7101/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/cwright7101/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/cwright7101/ghidra-intelgpu) — Intel Gen9–Xe2
- [ghidra-applegpu](https://github.com/cwright7101/ghidra-applegpu) — Apple AGX
- [ghidra-tpu](https://github.com/cwright7101/ghidra-tpu) — Google TPU

## License

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

[am009]: https://docs.amd.com/r/en-US/am009-versal-ai-engine
[ug1076]: https://docs.amd.com/r/en-US/ug1076-ai-engine-environment
