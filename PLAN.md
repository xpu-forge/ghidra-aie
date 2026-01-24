# ghidra-aie implementation plan

## Status

**Phase 2 (template upgrade + M1) complete.** The SLEIGH
module is restructured into per-topic `.sinc` files, three variants
(AIE-1 / AIE-ML / AIE-2) compile cleanly under Ghidra 12.0.4, and the
M1 family (S-slot scalar control / data-movement plus CTL-slot flow ops)
is encoded against AM009 mnemonics with placeholder opcode bytes flagged
`# TODO: AM009 verify`. Doc / script / test scaffolding mirrors
`ghidra-intelgpu`.

## Reference oracle

- **Disassembler**: `xchessdis` — ships with AMD Vitis. Linux-only,
  ~100 GB install footprint, requires a Vitis license. See
  [DEVELOPMENT.md — Reference disassembler](DEVELOPMENT.md#reference-disassembler)
  for the documented install path. **Not available on macOS.**
- **Encoding source**: AM009 (AI Engine Architecture Manual) + UG1076
  (Vitis AI Engine Tools and Flows) + the `Xilinx/mlir-aie` encoder
  (`include/aie/Dialect/AIEVec/IR/AIEVecOps.td` etc.).
- **Test corpus**: `tests/corpus/` — currently empty. Populated once a
  target Vitis release is pinned and a small AIE kernel can be built
  end-to-end.

## Milestones

### M1 — Scalar control + flow ops (✅ COMPLETE)

- **Constructors** in `aie_scalar.sinc` and `aie_flow.sinc`:
  - `NOPS` (S-slot no-op)
  - `MOVS Rd, Rs` (register copy)
  - `MOVS Rd, #imm` (12-bit immediate load)
  - `EVENT #imm` (architectural event)
  - `DONE` (tile completion)
  - `J target`, `JL target`, `JZ Rcond, target`, `JNZ Rcond, target`,
    `RET`
- **Total**: 10 constructors.
- **Validation**: UNVALIDATED operand bits — every opcode placement is
  tagged `# TODO: AM009 verify`. Names and architectural shape are from
  AM009 / UG1076. Bit positions require a target Vitis release and
  `xchessdis` cross-checking before they should be trusted.
- **SLEIGH**: `3 languages successfully compiled` under Ghidra 12.0.4.

### M2 — Memory / AGU slot (LDA / LDB / STA / PADD)

- **Estimated constructors**: ~12.
- **Sources**: AM009 Chapter "Address Generation Unit"; UG1076
  "Pointer Arithmetic" sections; `Xilinx/aie-rt`
  `src/io_backend/sw/xaie_io_pollmem.c` for stream-vs-memory dispatch.
- **Test corpus needed**: AIE kernel exercising vector loads + a strided
  pointer increment (`p0 += m0`).
- **Blockers**:
  - No Vitis install on host → cannot generate ground-truth `.text`.
  - Bundle-format bits for the load/store sub-formats not yet pinned.

### M3 — Vector / VPU slot (VMAC, VADD, VBROADCAST, VSHUFFLE, …)

- **Estimated constructors**: ~25 (varies by generation).
- **Sources**: AM009 Chapter "Vector Unit"; UG1076 "Vector Intrinsics".
- **Test corpus needed**: AIE-ML / AIE-2 kernel performing INT8 / BF16
  / FP32 vector MAC.
- **Blockers**: same Vitis dependency as M2.

### M4 — Scalar MAC slot + ALU arithmetic (ADDS, SUBS, MULS, MACS, shifts)

- **Estimated constructors**: ~15.
- **Sources**: AM009 "Scalar ALU" + "Scalar Multiplier" tables.

### M5 — 100% disasm + decompile-correct on a representative corpus

- **Stretch goal**. Estimated total constructors: 80-120.
- **Blockers**:
  - Wide-immediate (32-bit) MOVS via paired bundles.
  - Conditional-execution predicates on M / V slot ops.
  - Cascade-stream and tile-DMA event plumbing.
  - Per-generation accumulator widths.

## Iteration playbook

Follow the standard iteration loop:

```
1. Find unknown bytes: run xchessdis on the same bytes (or, until that
   is set up, dump them via scripts/DumpUnknown.java).
2. Match encoding from docs/opcodes.csv and docs/ENCODING.md.
3. Add constructor to the appropriate topic .sinc file
   (aie_scalar/alu/flow/memory/vector/float/misc).
4. Update docs/opcodes.csv with the new entry.
5. Recompile: $GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
6. Run DumpUnknown.java headless to confirm UNKNOWN count dropped.
7. Add binary to tests/corpus/ for regression.
```
