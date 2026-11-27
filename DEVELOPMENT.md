# Development guide — ghidra-aie

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.12+ for scripts/tests.

## Layout reminders

The Sleigh module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. The base
`aie_base.sinc` owns address spaces, registers, the 128-bit bundle
token map, the shared operand sub-tables, and the pcodeops representing
unmodeled hardware effects. Per-slot constructors live in topic files:

```
aie_scalar.sinc    S-slot scalar control / data-movement (M1)
aie_alu.sinc       S-slot arithmetic (M4 future)
aie_flow.sinc      CTL-slot branch / call / return (M1)
aie_memory.sinc    A/B/C slot AGU loads + stores (M2 future)
aie_vector.sinc    V slot VPU (M3 future)
aie_float.sinc     V slot FP32 / BF16 MAC paths (M3+ future)
aie_misc.sinc      locks / events / stream / cascade (M2+ future)
```

Each per-variant slaspec is a thin shell that `@include`s the topic files
and declares two top-level bundle constructors:

```
:^SOP    is s_format=0 & SOP ; tok1_full=0 ; tok2_full=0 ; tok3_full=0
{ AieBundleStart(); build SOP; AieBundleEnd(); }
```

…and the per-flow-mnemonic constructors emitted directly in
`aie_flow.sinc` (because their operand fields straddle tok0 and tok3).

## Canonical iteration playbook

```
1. Find unknown bytes: run reference disassembler on the same bytes
   (e.g. xchessdis for AIE)
2. Match encoding from docs/opcodes.csv and docs/ENCODING.md
3. Add constructor to the appropriate topic .sinc file
4. Update docs/opcodes.csv with the new entry
5. Recompile: $GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
6. Run DumpUnknown.java headless to confirm UNKNOWN count dropped
7. Add binary to tests/corpus/ for regression
```

Set `$GHIDRA_INSTALL_DIR` to your Ghidra 12.0.4 (or later) install; the
tests that need Ghidra skip when it is unset.

## Common Gradle tasks

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
gradle test                 # JUnit tests (none yet)
```

## SLEIGH iteration loop

```bash
# Compile a single variant to see syntax errors quickly:
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/aie_aie1.slaspec

# Compile all variants:
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
# expect: '3 languages successfully compiled'

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## VLIW bundle modeling

AIE instructions are 128-bit (16-byte) VLIW bundles. The chosen approach
is to model each bundle as four 32-bit SLEIGH tokens (tok0..tok3) chained
with `;` so any constructor advances the full 16 bytes. The bundle is
bracketed in the lifted p-code by `AieBundleStart` / `AieBundleEnd`
pcodeops so downstream analyzers can identify packet boundaries.

The `s_format` field at tok0 bits [28,31] selects between:

| `s_format` | Live slots | Phase |
|-----------|------------|-------|
| 0 | S only (NOPS / MOVS / EVENT / DONE) | M1 |
| 1 | S + CTL (J / JL / JZ / JNZ / RET)   | M1 |
| 2..15 | wider formats (AGU, VPU, MAC slots) | M2+ |

This composes with Ghidra's one-instruction-per-address model: each
16-byte step prints one bundle mnemonic with arguments, and the
underlying pcode carries the per-slot side effects.

## Recovering operand encodings

The AIE mnemonics are documented; bit-field positions are not always.
Useful evidence:

- **AM009** "Instruction Formats" tables — list the named bundle formats
  and the slot positions, but not always with full bit ranges. Cross-check
  against generated assembly.
- **Vitis aiecompiler / chess-cc** — produces an `.asm` listing alongside
  the `.elf`. Comparing the assembly to a hex dump of the `.text` section
  is the fastest way to nail down a real bundle layout.
- **`xchessdis` disassembler** — ships with Vitis; `xchesscc -S` prints
  per-bundle decoding annotated with format codes. See "Reference
  disassembler" below for install caveats.
- **MLIR / aie-rt open source repos** (`Xilinx/mlir-aie`, `Xilinx/aie-rt`)
  — these contain encoder source code in C++ and TableGen, which is the
  most direct ground truth.

## Reference disassembler

`xchessdis` is the canonical AIE bundle disassembler.

- **Source**: ships inside AMD Vitis (the AI Engine toolchain).
- **Platform**: Linux x86_64 only. **Does not run on macOS.** This
  workstation is macOS, so the install steps below are *documented* but
  not executed.
- **Footprint**: a full Vitis install is ~100 GB.
- **Licensing**: a Vitis AI Engine license is required at runtime.

Documented install procedure (Ubuntu 22.04 reference):

```bash
# 1. Download the AMD Unified Installer from amd.com/vitis (requires AMD
#    login). The 2024.2 release is the most recent at time of writing.
# 2. Run the installer GUI and choose "Vitis Unified Software Platform"
#    + "AI Engine Tools". Custom-target the install to /opt/Xilinx/Vitis.
# 3. Source the Vitis env:
source /opt/Xilinx/Vitis/2024.2/settings64.sh
# 4. Verify xchessdis is on PATH:
which xchessdis
xchessdis --help
```

For development on macOS, we work from the open-source ground-truth
sources (AM009, UG1076, `Xilinx/mlir-aie`) and validate against
`xchessdis` later in a Linux VM.

## CI

`.github/workflows/ci.yml` runs on push and pull request: Python lint
(black/flake8/isort), `gradle buildExtension`, `sleigh -a data/languages`
followed by a check that every language in the `.ldefs` has its `.sla`,
pytest, and a Trivy filesystem scan. The lint and test steps are advisory
(`|| true`).

`.github/workflows/release.yml` runs on `v*` tags and publishes the
extension ZIP, a CycloneDX SBOM and SHA256SUMS. See
[docs/SUPPLY_CHAIN.md](docs/SUPPLY_CHAIN.md) for details.
