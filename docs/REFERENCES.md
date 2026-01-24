# References

## Primary AMD/Xilinx documentation

| Citation key            | Title / URL |
|-------------------------|-------------|
| AM009                   | [Versal AI Engine Architecture Manual](https://docs.amd.com/r/en-US/am009-versal-ai-engine) |
| UG1076                  | [Vitis Unified Software Platform — AI Engine Tools and Flows](https://docs.amd.com/r/en-US/ug1076-ai-engine-environment) |
| UG1079                  | [Versal AI Engine Programming Guide](https://docs.amd.com/r/en-US/ug1079-ai-engine-kernel-coding) |
| AM009-Scalar-Unit       | AM009 Chapter "Scalar Unit" — scalar register file, S-slot opcodes |
| AM009-Control-Unit      | AM009 Chapter "Control Unit" — CTL-slot branches, lr, RET |
| AM009-Events            | AM009 Chapter "Event Logic" — EVENT, broadcast |
| AM009-Tile-Control      | AM009 Chapter "Tile Control" — DONE, reset, halt |
| AM009-VLIW-Format       | AM009 Chapter "Instruction Formats" — bundle layouts |
| AM009-Vector-Unit       | AM009 Chapter "Vector Unit" — VPU width, MAC pipeline (M3) |

## Open-source projects (encoder ground truth)

| Repo                            | URL |
|---------------------------------|-----|
| `Xilinx/aie-rt`                 | <https://github.com/Xilinx/aie-rt> |
| `Xilinx/aie_api`                | <https://github.com/Xilinx/aie_api> |
| `Xilinx/mlir-aie`               | <https://github.com/Xilinx/mlir-aie> |
| `Xilinx/embeddedsw` (AIE pkgs)  | <https://github.com/Xilinx/embeddedsw> |

`mlir-aie` is the most direct ground truth for opcode and bundle-format
bit positions because it contains the AIE assembler used by the MLIR
toolchain. AM009 and UG1076 document the *mnemonic* layer but tend to
abstract the bit positions.

## Reference disassembler

`xchessdis` (the Synopsys / Tensilica-derived disassembler that ships with
Vitis) is the canonical decoder for AIE bundles. It is Linux-only,
requires a Vitis license, and the Vitis install footprint is ~100 GB.
**This repo documents the install path but does not depend on it.** See
[`DEVELOPMENT.md` — Reference disassembler](../DEVELOPMENT.md#reference-disassembler).

## Sister repos in the accelerator collection

| Repo            | ISA                           |
|-----------------|-------------------------------|
| ghidra-cuda     | NVIDIA SASS                   |
| ghidra-amdgpu   | AMD RDNA / CDNA               |
| ghidra-intelgpu | Intel Gen9 – Xe2              |
| ghidra-applegpu | Apple AGX                     |
| ghidra-tpu      | Google TPU (UNVALIDATED)      |
| ghidra-ane      | Apple Neural Engine (UNVALIDATED) |
| ghidra-aie      | AMD Xilinx Versal AI Engine (this repo) |
