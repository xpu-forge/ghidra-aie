# Risk Assessment

## Overview

ghidra-aie is a Ghidra processor module that adds AMD Xilinx Versal AI
Engine (AIE / AIE-ML / AIE-2) disassembly and decompilation support. It
processes untrusted binary input (AIE tile ELF files and raw VLIW
streams) within Ghidra's sandboxed JVM environment.

## Risk Categories

### Input Processing (Low Risk)
- **ELF parsing**: Uses Ghidra's built-in ELF loader for the host-side
  Versal program (Arm Cortex-A72/R5F). The module has no loader of its
  own: tile-side AIE binaries are imported with Ghidra's raw-binary
  import, which bounds-checks access. Malformed files produce error
  messages, not crashes.
- **Instruction decoding**: SLEIGH-based decoding is sandboxed within
  Ghidra's framework. Unknown 16-byte bundles produce "UNKNOWN"
  placeholders rather than tripping the JVM.

### Supply Chain (Low Risk)
- **No external dependencies**: Build depends only on the Ghidra SDK.
- **No network access**: The module operates entirely offline.
- **Pinned Ghidra version**: CI and release download a fixed Ghidra
  release and check its SHA-256; build reproducibility has not been verified.
- **SBOM provided**: CycloneDX SBOM and SHA256SUMS in release artifacts.

### Information Disclosure (Low Risk)
- **No telemetry or data collection**: The module does not phone home.
- **Local processing only**: All analysis runs on the local machine.
- **No credential handling**: The module does not manage any secrets.

## Mitigations

1. All AIE bundle reads check 16-byte boundaries before byte access.
2. The `AieAnalyzer` does not exec, fork, or shell out.
3. SLEIGH pcodeops for AIE-specific effects (`AieEvent`, `AieLockAcquire`,
   etc.) are pure side-effect markers — they do not invoke external code.
4. The Ghidra JVM sandbox provides memory safety guarantees.

## Known semantic gaps / UNVALIDATED items

### Per-generation MAC dtype attach split

`data/languages/aie_<gen>_ext.sinc` carries a per-generation
`attach names [ v_dtype ]` table.  The membership matrix is derived from
AM009 § "Vector Unit Data Types" and UG1076 § "MAC Intrinsics":

| code | AIE-1            | AIE-ML            | AIE-2 |
|-----:|------------------|-------------------|-------|
| 0    | RSV_AIE1_I8      | I8                | I8    |
| 1    | I16              | I16               | I16   |
| 2    | I32              | I32               | I32   |
| 3    | RSV_AIE1_BF16    | BF16              | BF16  |
| 4    | FP32             | RSV_AIEML_FP32    | FP32  |
| 5    | CI16             | CI16              | CI16  |
| 6    | CI32             | CI32              | CI32  |
| 7    | RSV7             | RSV7              | RSV7  |

UNVALIDATED: the exact mnemonic strings ("BF16", "FP32", "CI16", "CI32")
are taken from AM009; cross-checking against `xchessdis` output is parked
until a Vitis-equipped Linux host is available (per `DEVELOPMENT.md`).
Disagreements would manifest as cosmetic label drift, not as semantic
mis-decode — the `v_dtype` field is display-only and the underlying
v_op + cx_slot discriminators are what drive constructor selection.
