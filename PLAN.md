# ghidra-aie implementation plan

## Status

**Phase 3 / M2 (M-slot loads/stores) complete** as of commit `21eb108`
("Phase 3 M2: M-slot loads/stores from AM009"). The SLEIGH module is
structured into per-topic `.sinc` files (`aie_base`, `aie_scalar`,
`aie_alu`, `aie_flow`, `aie_memory`, `aie_vector`, `aie_float`,
`aie_misc`) and all three variants — `aie_aie1.slaspec`,
`aie_aieml.slaspec`, `aie_aie2.slaspec` — compile cleanly under
Ghidra 12.0.4 (`sleigh -a data/languages` reports "3 languages
successfully compiled").

Milestones in flight:

- **M1 (S-slot scalar control + CTL-slot flow)** — COMPLETE (Phase 2).
  10 constructors live in `aie_scalar.sinc` (5) and `aie_flow.sinc` (5).
- **M2 (M-slot loads/stores via A/B/C AGU)** — COMPLETE (commit
  `21eb108`). 17 constructors plus 10 effective-address sub-tables in
  `aie_memory.sinc`, gated on `s_format = 2`.
- **M3 (V-slot vector ALU)** — COMPLETE (scaffold). 19 constructors in
  `aie_vector.sinc` (VADD/VSUB/VMUL/VMAC/VMIN/VMAX/VABS/VNEG/VBCST/
  VBCST.I/VSEL/VSHIFT.R/VSHIFT.I/VPACK/VUNPACK/VSHUFFLE/VREDUCE_ADD/
  VREDUCE_MIN/VREDUCE_MAX), gated on `s_format = 3 & cx_slot = 0`.
- **M4 (A/B/C MAC slots)** — COMPLETE (scaffold). 14 constructors in
  `aie_mac_a.sinc` (4), `aie_mac_b.sinc` (4) and `aie_mac_c.sinc` (6,
  including UPS/SRS), gated on `s_format = 3 & cx_slot = 1/2/3`, with
  per-generation dtype tables in `aie_<gen>_ext.sinc`.
- **M5 (decompile-correct + ABI inference + 100% AM009 coverage)** —
  not started; depends on M3+M4 plus the validation oracle.

Every constructor remains tagged `# TODO: AM009 verify` on its opcode
bits because no run of the reference disassembler has yet pinned the
bit positions on this host.

## Production target

"Production" for `ghidra-aie` means **full AIE / AIE-ML / AIE-2
instruction coverage as published in AMD AM009 (AI Engine Architecture
Manual) and UG1076 (Vitis AI Engine Tools and Flows), cross-referenced
against `Xilinx/mlir-aie` encoder tables** (in particular
`include/aie/Dialect/AIE/IR/AIEOps.td`,
`include/aie/Dialect/AIEVec/IR/AIEVecOps.td`, and the assembler/encoder
sources under `lib/Target/`). Concretely:

1. Every mnemonic that AM009's per-slot opcode tables list for the S /
   M (A/B/C) / V / CTL slots — across **all three** generations —
   maps to a SLEIGH constructor with real semantics.
2. The full bundle-format space (S-only, flow, memory, vector, MAC
   variants) decodes without falling through to `unk` for any input
   the reference disassembler accepts.
3. Per-generation deltas (AIE-1 vs AIE-ML vs AIE-2 vector widths,
   accumulator widths, supported MAC dtypes, FP32 vector path) are
   gated via the three slaspec entry points.
4. The decompiler produces readable C-ish output for typical AIE kernel
   bodies (load-mac-store loops, pointer-modifier sequences,
   tile-control fences).

Out of scope: cascade-stream / NoC-DMA tile orchestration is modeled
only as opaque pcodeops (`AieEvent`, `AieDone`, `AieLoad`, `AieStore`).
Tile-fabric routing tables and the PL-side shim DMA are out of scope
for the processor module — they live in Ghidra loader / analyzer
plug-ins, not in SLEIGH.

## Production criteria

Each milestone must satisfy **all six gates** before it is marked
complete:

1. **Encoding citation.** Every constructor block carries an inline
   comment naming the source row:
   - `AM009 § <section>` for the AI Engine Architecture Manual, or
   - `UG1076 ch. <N> "<title>"` for the Vitis AI Engine tooling guide,
     or
   - `mlir-aie:<path>:<line-or-symbol>` for the LLVM/MLIR encoder
     tables (e.g. `mlir-aie:include/aie/Dialect/AIEVec/IR/AIEVecOps.td:VMAC`).
   Placeholder placements still carry the citation plus
   `# TODO: AM009 verify` until the bit positions are confirmed.
2. **SLEIGH compile.** `$GHIDRA_INSTALL_DIR/support/sleigh -a
   data/languages` emits **"3 languages successfully compiled"** with
   zero errors. Warnings are tolerated only for the deliberately
   unused sub-tables (`SOP`, `AEa`, `BEa`, `CEa`) until the matching
   slot wiring lands.
3. **opcodes.csv synchronization.** Every newly-encoded opcode appears
   in `docs/opcodes.csv` with `hex,decimal,mnemonic,category,operands,
   description,source` populated. The `source` column quotes the same
   citation key used in the `.sinc` file.
4. **Pytest passes.** `python3 -m pytest tests/ -v` is green
   (`test_sleigh_compile.py` plus `test_decode_coverage.py`). New
   mnemonic rows are added to the coverage assertion list for the
   relevant milestone.
5. **Real SLEIGH semantics.** Arithmetic, loads, stores, and pointer
   updates use native SLEIGH operators and memory access (`*[dmem]`)
   so the decompiler tracks dataflow. Opaque pcodeops
   (`AieEvent`, `AieDone`, `AieLoad`, `AieStore`, future `AieVMAC`,
   `AieVAdd`, etc.) are used only where SLEIGH cannot natively model
   the operation (vectors wider than 8 bytes, accumulator state,
   architectural events). Every introduction of an opaque pcodeop is
   justified in the milestone notes.
6. **Variant gating.** AIE-1 / AIE-ML / AIE-2 deltas are confined to
   `.slaspec`-level `@include` directives, not to runtime checks. New
   per-generation extensions (e.g. AIE-2 FP32 VMAC) land in dedicated
   `aie_<gen>_ext.sinc` fragments referenced only from the matching
   slaspec.

A milestone is "production-ready (scaffold)" when criteria 1–6 hold
with `# TODO: AM009 verify` tags still in place. It becomes
"production-ready (validated)" only once `xchessdis` has confirmed the
bit layout on at least one captured `.text` blob per generation.

## Reference oracle

- **Disassembler**: `xchessdis` — ships with AMD Vitis (AI Engine
  toolchain). Linux-only, requires a Vitis license, ~100 GB install
  footprint. See `DEVELOPMENT.md` § "Reference disassembler" for the
  documented install path. **Not available on macOS**, so
  no current milestone can be promoted past "scaffold".
- **Encoding sources**:
  - **AM009** — *AI Engine Architecture Manual* (AMD/Xilinx). The
    primary reference for slot opcodes, AGU pointer arithmetic, and
    per-generation accumulator widths.
  - **UG1076** — *Vitis AI Engine Tools and Flows* (AMD/Xilinx).
    Adds intrinsics-level mnemonics and worked examples of the bundle
    format.
  - **`Xilinx/mlir-aie`** — open-source MLIR dialect + encoder. The
    files
    `include/aie/Dialect/AIEVec/IR/AIEVecOps.td`,
    `include/aie/Dialect/AIE/IR/AIEOps.td`,
    `lib/Target/AIETargetCDODirect.cpp`, and the assembler-level
    encoders under `lib/Targets/` give the closest thing to a public
    bit-level reference and are the canonical fall-back when AM009
    is ambiguous.
- **Test corpus**: `tests/corpus/` — currently empty. Populated only
  once a target Vitis release is pinned and a small AIE kernel
  (`.elf` plus disassembled `.text`) can be built end-to-end on a
  Linux host with Vitis installed.

## Milestones

### M1 — S-slot scalar control + CTL-slot flow ops  ✅ COMPLETE (Phase 2)

- **Family**: S-slot scalar control / data-movement plus CTL-slot
  branches.
- **Constructors (10)** in `aie_scalar.sinc` and `aie_flow.sinc`:
  `NOPS`, `MOVS Rd,Rs`, `MOVS Rd,#imm12`, `EVENT #imm`, `DONE`,
  `J target`, `JL target`, `JZ Rcond,target`, `JNZ Rcond,target`,
  `RET`.
- **Source citations**:
  - AM009 § "Scalar Unit" — S-slot opcode table.
  - AM009 § "Control Unit" — CTL-slot branch opcode table.
  - AM009 § "Events" / § "Tile Control" — `EVENT` and `DONE`.
- **Acceptance criteria** (all met):
  - 3 SLEIGH variants compile cleanly.
  - `docs/opcodes.csv` carries rows `0x00`, `0x10`, `0x11`, `0x40`,
    `0x41`, `0xC0`–`0xC3`, `0xCF`.
  - `test_decode_coverage.py` asserts every M1 mnemonic is present.
- **Known blocker (carries forward)**: opcode bits are placed by
  AM009 mnemonic ordering, not by oracle confirmation; every row
  is tagged `# TODO: AM009 verify`. Promotion to "validated" needs
  `xchessdis` on a captured tile blob.

### M2 — M-slot loads/stores (LDA / LDB / STA / STB / VLDA / VSTA / PADD)  ✅ COMPLETE (commit `21eb108`)

- **Family**: A / B / C AGU loads and stores plus the AGU pointer-add
  helper, gated on `s_format = 2` (memory-bundle format).
- **Constructors (17)** in `aie_memory.sinc`, plus 10 effective-address
  sub-table rules (`AEa`, `BEa`, `CEa` covering plain, post-mod,
  pre-mod, and imm-offset addressing):
  - LDA word / LDA.H / LDA.HS / LDA.B / LDA.BS  — A-slot word & sub-word
    loads, zero- and sign-extended.
  - LDB word / LDB.H / LDB.B                    — B-slot word & sub-word
    loads.
  - STA / STA.H / STA.B                         — C-slot word / half /
    byte stores to A-bank.
  - STB / STB.H                                 — C-slot stores to
    B-bank.
  - VLDA / VSTA                                 — vector load / store
    (opaque pcodeop because vector width is 256–1024 bits).
  - PADD pN, mK                                 — AGU pointer-add helper.
- **Source citations**:
  - AM009 § "Address Generation Unit".
  - AM009 § "Memory Operations".
  - UG1076 § "Pointer Arithmetic" (post-mod / pre-mod / imm-offset).
  - `Xilinx/aie-rt` `src/io_backend/sw/xaie_io_pollmem.c` — used to
    cross-check stream-vs-memory dispatch.
- **Semantics**: scalar load/store use native `*[dmem]:N`. Pointer
  post-/pre-increment mutates the pointer register so dataflow sees
  the update. Vector L/S route through `AieLoad` / `AieStore` opaque
  pcodeops (criterion-5 justification: SLEIGH cannot natively model a
  1024-bit memory transfer).
- **Acceptance criteria** (all met):
  - 3 SLEIGH variants compile cleanly with `aie_memory.sinc` included.
  - `docs/opcodes.csv` carries the `0xD4`-`0xDA` family entries
    (LDA/LDB/STA/STB/VLDA/VSTA/PADD and their width variants).
  - `test_decode_coverage.py` asserts every M2 mnemonic.
- **Known blocker (carries forward)**: opcode bits in the
  `a_op_lo` / `b_op_lo` / `c_op_lo` and `ctl_op` fields are placed
  consistent with AM009 mnemonic ordering but unverified. The 0x4
  / 0x5 / 0x6 / 0x7 / 0x8 / 0x9 / 0xA `ctl_op` values that
  discriminate the active slot are flagged `# TODO: AM009 verify`.

### M3 — V-slot vector ALU (VADD / VSUB / VMAC / VBROADCAST / VSHUFFLE / VMIN / VMAX / VREDUCE_ADD …)

- **Family**: V-slot single-issue vector ALU (the broad VPU surface;
  multi-cycle MAC plumbing lands in M4).
- **Estimated constructors**: ~25 top-level forms, varies by
  generation:
  - AIE-1: VADD/VSUB/VBROADCAST/VSHUFFLE/VREDUCE_ADD/VMIN/VMAX at
    INT16/INT32/CINT16/FP32; ~12 ctors with dtype sub-table.
  - AIE-ML: adds INT8 / BF16 paths (~6 ctors).
  - AIE-2: adds FP32 VADD/VSUB (~4 ctors); FP32 VMAC is M4.
  - Plus per-lane permutes and width modifiers (~3 ctors).
- **Source citations**:
  - AM009 § "Vector Unit" (per-generation opcode tables).
  - UG1076 § "Vector Intrinsics" (chess intrinsics → mnemonic mapping).
  - `mlir-aie:include/aie/Dialect/AIEVec/IR/AIEVecOps.td` — the
    canonical bit-level reference for the vector dialect; rows like
    `aievec.add`, `aievec.sub`, `aievec.broadcast`, `aievec.shuffle`.
- **Encoding pattern**: the V-slot opcode currently reserved at
  `tok2 bits[0..15]` (`v_op` in `aie_base.sinc`) will be promoted to a
  full sub-table with dtype + width modifiers. A new `VOP` sub-table
  mirrors the M1 `SOP` pattern; per-generation extensions land in
  `aie_aieml_ext.sinc` / `aie_aie2_ext.sinc` (gated via slaspec
  `@include`).
- **Acceptance criteria**:
  - 3 SLEIGH variants compile cleanly with the V slot active.
  - All listed mnemonics appear in `docs/opcodes.csv` with
    `category=vector` and per-generation source-row citations.
  - `test_decode_coverage.py::test_m3_vector_ops` asserts the new
    opcode bytes.
  - Vector operations either use real SLEIGH (where representable —
    e.g. small INT16 lane counts in AIE-1) or named opaque pcodeops
    (`AieVAdd`, `AieVMul`, `AieVBroadcast`, `AieVShuffle`,
    `AieVReduceAdd`, …). Each opaque pcodeop is justified in the
    file header.
  - Variant gating: AIE-ML INT8 / BF16 ctors do not appear in the
    AIE-1 slaspec; AIE-2 FP32 ctors do not appear in AIE-1 or AIE-ML.
- **Blockers**:
  - No Vitis on host → can't ground-truth bit layout against
    `xchessdis`.
  - V-slot operand fields (`v_op`, `v_rd`, `v_rs`, `v_rt`, `v_dtype`,
    `v_lanes`) need to be added to `aie_base.sinc` and pinned to a
    bit layout consistent with the AM009 vector-bundle figure. A
    spike branch (`feature/m3-v-slot-tokens`) is needed before the
    layout lands on main to confirm no regression in M1/M2.
  - Lane-mask field width is generation-dependent (128 lanes on
    AIE-ML/AIE-2 needs a wider mask than AIE-1's 32-lane mask).
- **Risk**: highest-fidelity risk of the M3-M4 pair. Wrong bit
  layout here cascades into M4 (MAC slot reuses V-slot operand
  fields).

### M4 — A/B/C MAC slots + scalar MAC (M-slot arithmetic)

- **Family**: the multi-cycle MAC pipeline that drives the AIE's
  headline throughput, plus the residual scalar ALU ops
  (ADDS / SUBS / ANDS / ORS / XORS / SHLS / SHRS / ASRS / MULS / MACS)
  that `aie_alu.sinc` currently stubs.
- **Estimated constructors**: ~30 across the MAC + scalar arithmetic
  surface:
  - Scalar ALU (M-slot scalar path): ~10 ctors (ADDS/SUBS/ANDS/ORS/
    XORS/SHLS/SHRS/ASRS/MULS/MACS — reg-reg and reg-imm forms).
  - Vector MAC, AIE-1: VMAC INT16×INT16→INT48 acc, CINT16 variants,
    FP32 MAC — ~5 ctors.
  - Vector MAC, AIE-ML extensions: INT8 MAC, BF16 MAC, mixed-precision
    forms — ~6 ctors in `aie_aieml_ext.sinc`.
  - Vector MAC, AIE-2 extensions: FP32 vector MAC, expanded INT8
    variants — ~5 ctors in `aie_aie2_ext.sinc`.
  - Accumulator / shift-round / saturate state ops (SRS, UPS, etc.):
    ~4 ctors.
- **Source citations**:
  - AM009 § "Scalar ALU" + § "Scalar Multiplier" tables.
  - AM009 § "MAC Pipeline" + § "Accumulator File"
    (per-generation widths: AIE-1 = 48b, AIE-ML / AIE-2 = wider).
  - UG1076 § "MAC Intrinsics" + § "Saturation, Rounding, Shifting".
  - `mlir-aie:include/aie/Dialect/AIEVec/IR/AIEVecOps.td` — `aievec.mac`,
    `aievec.srs`, `aievec.ups`.
- **Encoding pattern**: introduces a discriminator between the A/B/C
  MAC sub-slots (currently fixed to AGU loads/stores in M2). The
  `ctl_op` field gets extended to cover MAC-bundle formats (`s_format
  = 3` reserved per AM009). Accumulator state is modeled either by
  a fresh address space `acc:` (preferred — lets the decompiler track
  it) or by an opaque pcodeop pair (`AieAccLoad` / `AieAccStore`) if
  the live-range modeling proves too noisy.
- **Acceptance criteria**:
  - 3 SLEIGH variants compile cleanly.
  - All listed mnemonics in `docs/opcodes.csv` with per-generation
    citations.
  - `test_decode_coverage.py::test_m4_mac_ops` covers scalar ALU,
    AIE-1 MAC, AIE-ML MAC extensions, and AIE-2 MAC extensions
    separately.
  - Decompiler test: a synthetic `acc += a*b` loop body decompiles
    to a readable expression (no opaque-pcodeop block in the inner
    loop where SLEIGH semantics suffice).
- **Blockers**:
  - M3 must land first (V-slot operand layout is shared).
  - Accumulator-register file modeling decision: a new `acc:` space
    in `aie.pspec` vs opaque pcodeops. Spike branch
    (`feature/m4-acc-space`) decides; default plan is `acc:` space.
  - Per-generation accumulator widths require three parallel rows in
    `docs/opcodes.csv` for each MAC mnemonic.

### M5 — Decompile-correct + ABI inference + 100% AM009 coverage

- **Family**: closes the long tail of AM009 opcodes that didn't fit
  M1–M4, plus calling-convention / ABI modeling, plus stretch
  decompiler quality.
- **Estimated constructors**: 80–120 cumulative across M1–M5 (long
  tail of ~10–20 leftover from M1-M4 plus refactor splits). Includes:
  - Wide-immediate (32-bit) MOVS via paired bundles (AM009 documents
    this as a bundle-pair encoding).
  - Conditional-execution predicates on M- and V-slot ops.
  - Cascade-stream and tile-DMA event plumbing (modeled as named
    pcodeops; not full semantic emulation).
  - Per-generation accumulator-width refinements driven by corpus
    diff.
- **Source citations**: any AM009 row that disassembles differently
  from this SLEIGH spec on a captured `.text` blob from `xchessdis`.
- **ABI inference**:
  - AIE calling convention is documented in AM009 § "Software
    Programming Model" and UG1076 § "ABI". Model in `aie.cspec`:
    argument registers, return-value register, callee-saved set,
    stack/frame-pointer convention.
  - Stack-frame analysis: emit locals decompile via the existing
    `dmem` space; recover frame size from the canonical
    prologue/epilogue patterns.
  - Tile-control register file: auto-create enum data types for the
    well-known event IDs and tile-status registers (currently
    surfaced only via `AieEvent(#imm)`).
- **Acceptance criteria**:
  - 3 SLEIGH variants compile cleanly with the full opcode surface.
  - `DumpUnknown.java` headless run reports ≥99% byte coverage on
    every blob in `tests/corpus/`.
  - `xchessdis`-vs-Ghidra listing diff produces only cosmetic deltas
    (operand spacing, mnemonic case) on a representative AIE kernel
    per generation (≥3 kernels each for AIE-1 / AIE-ML / AIE-2).
  - Decompiler output for a representative load-mac-store loop is
    readable C-ish (no stray opaque-pcodeop calls where SLEIGH
    semantics could represent the operation).
- **Blockers**:
  - Vitis install + at least one AIE kernel per generation built
    end-to-end (this is the unblocker for *every* earlier
    milestone's "validated" promotion too).
  - Corpus access — needs three kernels per generation pulled from
    a Vitis-built `.elf` plus the matching `xchessdis` listing.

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

## Notes

- **No leaked-IP material.** All encoding citations point to public
  AMD/Xilinx documentation (AM009, UG1076), public open-source
  repositories (`Xilinx/mlir-aie`, `Xilinx/aie-rt`), or first-party
  observations from `xchessdis` output on user-supplied binaries.
- **Variant deltas.** AIE-1 / AIE-ML / AIE-2 differ principally in
  vector width, accumulator width, supported dtypes (INT8 and BF16
  added in AIE-ML, FP32 vector MAC added in AIE-2), and a handful of
  new opcodes per generation. The three slaspec entry points
  (`aie_aie1.slaspec`, `aie_aieml.slaspec`, `aie_aie2.slaspec`)
  select the appropriate `aie_<gen>_ext.sinc` fragments via
  `@include`; the shared core in `aie_base.sinc` plus the topic
  `.sinc` files is identical across variants.
- **Bundle format selectors** (used throughout the topic files):
  - `s_format = 0` — S-only scalar bundle (M1).
  - `s_format = 1` — flow / branch bundle (M1).
  - `s_format = 2` — memory / AGU bundle (M2).
  - `s_format = 3` — "complex" bundle: V-slot (M3) or A/B/C-MAC (M4).
    Sub-discriminated by `cx_slot` (an alias of `ctl_op` at tok3 bits
    [24,27]):
    - `cx_slot = 0x0` — V-slot vector ALU (M3, `aie_vector.sinc`).
    - `cx_slot = 0x1` — A-slot MAC pipeline (M4, reserved).
    - `cx_slot = 0x2` — B-slot MAC pipeline (M4, reserved).
    - `cx_slot = 0x3` — C-slot MAC pipeline (M4, reserved).
    - `cx_slot = 0x4..0xF` — reserved for additional MAC sub-formats.

## Validation friction (NOT infeasibility)

AIE differs from the TPU/ANE infeasibility case (see those repos'
PLAN.md for the no-oracle framing): AIE *has* a canonical reference
disassembler, it's just gated behind:

- **Linux x86_64 only** — Vitis Unified Software Platform does not run
  on macOS or Windows ARM.
- **Active AMD developer account + Vitis license** — required to
  download Vitis. AMD historically distributes the installer free for
  personal/educational use, but the licensing terms forbid CI runners
  without further negotiation.
- **~100 GB install footprint** — Vitis Unified is one of the largest
  EDA tool distributions in current use.

### What's available

- **`xchessdis`** — the canonical disassembler shipped with Vitis. Run
  on AIE `.elf` output of `xchesscc`.
- **`xchesscc -S`** — Vitis assembler with -S = emit assembly listing.
- **AM009** — Versal AI Engine Architecture Manual. Public,
  authoritative, every encoding cited inline in the Phase 2/3 .sinc
  files (`# TODO: AM009 verify` markers throughout).
- **UG1076** — Vitis AI Engine Tools and Flows.
- **`mlir-aie`** (github.com/Xilinx/mlir-aie) — open-source mid-level
  IR. Useful for round-trip checks but not bit-exact disassembly.

### What's gated

- macOS (current dev environment) cannot run xchessdis. The Phase 6
  validation push installed envydis/llvm-objdump/riscv-tools for sister
  repos but cannot install Vitis here.
- CI cannot use Vitis without a licensed Linux runner.

### Acceptance criteria when validation becomes available

For each milestone, run `xchessdis` on a small synthetic AIE program
and diff against Ghidra's SLEIGH disassembly. The AM009-cited
constructors in `data/languages/aie_*.sinc` should match byte-for-byte;
any mismatch surfaces a real SLEIGH bug.

**Production-ready bar**: AM009-cited constructors validate cleanly on
a Vitis-licensed Linux workstation; any that don't validate get
explicitly marked `UNVALIDATED-XCHESSDIS` in `docs/opcodes.csv` so the
gap is visible without the validation re-running.

### What unblocks practical validation

- **Tier 1** (high-friction, achievable today): a contributor with a
  Vitis-licensed Linux workstation runs the diff and reports results
  here as a PR.
- **Tier 2** (lower-friction): AMD ships a license-free standalone
  `xchessdis` binary (precedent: the open `xclbinutil` Xilinx ships
  for FPGA bitstream inspection — no Vitis dependency).
- **Tier 3** (open ecosystem): `mlir-aie` evolves into a round-trip-
  capable validator (assemble → disassemble in pure open-source
  tooling).

### Difference from the TPU/ANE case

The TPU and ANE PLAN.mds carry "Validation infeasibility" sections
because *no public oracle exists at any access tier*. AIE has a
canonical disassembler that exists today; the friction is licensing
and platform, not the absence of the tool. This means AIE is
"production-ready-pending-validation-pass" rather than
"production-ready-as-far-as-public-info-permits".
