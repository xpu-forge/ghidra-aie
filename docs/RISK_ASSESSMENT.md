# Risk Assessment

## Overview

ghidra-aie is a Ghidra processor module that adds AMD Xilinx Versal AI
Engine (AIE / AIE-ML / AIE-2) disassembly and decompilation support. It
processes untrusted binary input (AIE tile ELF files and raw VLIW
streams) within Ghidra's sandboxed JVM environment.

## Risk Categories

### Input Processing (Low Risk)
- **ELF parsing**: Uses Ghidra's built-in ELF loader for the host-side
  Versal program (Arm Cortex-A72/R5F). Tile-side AIE binaries are loaded
  via the placeholder `AieLoader` which reads raw bytes; bounds are
  checked before access. Malformed files produce error messages, not
  crashes.
- **Instruction decoding**: SLEIGH-based decoding is sandboxed within
  Ghidra's framework. Unknown 16-byte bundles produce "UNKNOWN"
  placeholders rather than tripping the JVM.

### Supply Chain (Low Risk)
- **No external dependencies**: Build depends only on the Ghidra SDK.
- **No network access**: The module operates entirely offline.
- **Reproducible builds**: CI builds from source with pinned Ghidra
  version (12.0.4).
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
