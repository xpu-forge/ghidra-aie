# Development guide — ghidra-aie

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.12+ for scripts/tests.

## Layout reminders

The Sleigh module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. Per-variant
slaspecs `@include` the shared `aie_base.sinc`.

When adding a new variant:

1. Add a `<language>` entry to `data/languages/aie.ldefs`.
2. Add a new `aie_<variant>.slaspec` that `@include`s `aie_base.sinc`.
3. Re-run `sleigh -a data/languages` to confirm the spec compiles.
4. Update `README.md` table and `AieAnalyzer.canAnalyze` if needed.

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

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## VLIW bundle modeling

AIE instructions are 128-bit (16-byte) VLIW bundles. The current strategy
uses SLEIGH sub-tables — one per slot (`SSLOT`, `MSLOT`, `VSLOT`, `ASLOT`,
`BSLOT`, `CSLOT`, `CTLSLOT`) — and a top-level constructor that
concatenates one match from each sub-table into the displayed bundle
mnemonic. The bundle is bracketed by `AieBundleStart` / `AieBundleEnd`
pcodeops so downstream analyzers can identify packet boundaries.

This is the "slot-by-slot with bundle-start/end pcodeops" approach
(rather than treating the bundle as one opaque mnemonic). It composes
with Ghidra's one-instruction-per-address model: each 16-byte step
prints multiple slot mnemonics on one line, but the underlying pcode
exposes the per-slot ops.

## Recovering operand encodings

The mnemonics are documented; the bit-field positions are not always.
Useful evidence:

- **AM009** "Instruction Formats" tables — list the named bundle formats
  and the slot positions, but not always with full bit ranges. Cross-check
  against generated assembly.
- **Vitis aiecompiler / chess-cc** — produces an `.asm` listing alongside
  the `.elf`. Comparing the assembly to a hex dump of the `.text` section
  is the fastest way to nail down a real bundle layout.
- **`xchess` disassembler** — ships with Vitis; `xchesscc -S` prints
  per-bundle decoding annotated with format codes.
- **MLIR / aie-rt** open source repos
  (`Xilinx/mlir-aie`, `Xilinx/aie-rt`) — these contain encoder source
  code in C++ and TableGen, which is the most direct ground truth.

## CI

`.github/workflows/ci.yml` runs on push/PR:

- Python lint (black/flake8/isort) — currently lenient (`|| true`).
- Java build via `gradle buildExtension`.
- `sleigh -a data/languages` to validate the SLEIGH module.
- Pytest for `tests/`.
- Trivy filesystem scan.

`.github/workflows/release.yml` runs on `v*` tags and creates a GitHub
release with the extension ZIP and SHA256SUMS.
