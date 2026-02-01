# AMD Xilinx Versal AI Engine (AIE) Instruction Encoding Reference

**STATUS: PARTIALLY VALIDATED — mnemonics and architectural shape are
public per AM009 / UG1076 / UG1079, but exact bit-field placements for
the M1 family below are best-effort placements consistent with the AM009
mnemonic ordering. Precise opcode/operand bit positions require
cross-checking against `xchessdis` output (see DEVELOPMENT.md). Every
position in this document is marked with a citation key in
`docs/opcodes.csv`; positions that are TODO are flagged in-line.**

## Instruction width

AIE programs are fetched in **128-bit (16-byte) VLIW bundles** aligned to
16-byte boundaries. Each bundle issues across up to seven functional-unit
slots in a single cycle (per AM009 "VLIW Bundle Format"):

| Slot | Function | Phase modeled |
|------|----------|---------------|
| S    | Scalar ALU / control flow | M1 (this phase) |
| M    | Scalar MUL / MAC          | M4 (future) |
| V    | SIMD vector / VPU         | M3 (future) |
| A    | Load AGU 0 (LDA)          | M2 (future) |
| B    | Load AGU 1 (LDB)          | M2 (future) |
| C    | Store AGU (STA)           | M2 (future) |
| CTL  | Control / branch helper   | M1 (partial) |

Idle slots emit per-slot no-ops: `NOPS`, `NOPM`, `NOPV`, `NOPA`, `NOPB`,
`NOPC`, `NOPX`.

## Token layout

SLEIGH tokens are limited to 64 bits, so the 128-bit bundle is split
across four 32-bit tokens:

```
+---------+---------+---------+---------+
|  tok0   |  tok1   |  tok2   |  tok3   |
| S slot  | M slot  | V slot  |A/B/C/CTL|
| +imm12  |  NOP    |  NOP    |  +cond  |
+---------+---------+---------+---------+
```

### Token 0 (bits [31:0]) — S slot

| Bits | Field | Description |
|------|-------|-------------|
| [7:0]   | `s_op`        | S-slot opcode (8 bits) |
| [11:8]  | `s_rd`        | S-slot destination register (r0..r15) |
| [15:12] | `s_rs`        | S-slot source register (r0..r15) |
| [27:16] | `s_imm12`     | 12-bit immediate (zero-extended) |
| [27:16] | `s_imm12_sx`  | 12-bit immediate (sign-extended) — branch offset |
| [31:28] | `s_format`    | Bundle format selector (0=scalar-only, 1=flow) |

### Token 1 (bits [31:0]) — M slot

In the scalar-only and flow bundle formats this is the M-slot NOP encoding.
The full 32-bit `tok1_full` field is required to be zero in the M1 bundle
patterns. Real M-slot decoding lands in M4.

### Token 2 (bits [31:0]) — V slot

In the scalar-only and flow bundle formats this is the V-slot NOP. Real
V-slot decoding lands in M3.

### Token 3 (bits [31:0]) — A / B / C / CTL slots packed

| Bits | Field | Description |
|------|-------|-------------|
| [7:0]   | `a_op`        | A-slot (load AGU 0) opcode — NOP in M1 |
| [15:8]  | `b_op`        | B-slot (load AGU 1) opcode — NOP in M1 |
| [23:16] | `c_op`        | C-slot (store AGU) opcode — NOP in M1 |
| [27:24] | `ctl_op`      | CTL-slot opcode (J/JL/JZ/JNZ/RET) |
| [31:28] | `ctl_cond_rs` | Condition source GPR (JZ/JNZ) |

## Register file

### General-purpose scalar registers

```
r0 .. r15      (16 x 32-bit, AM009 "Scalar Register File")
```

### Special / control registers (AM009 control register set)

```
pc   program counter
lr   link register (call/return)
sp   stack pointer
sr   status register
fc   fetch counter / flow control
ls   loop start
le   loop end
lc   loop count
```

### Pointer / modifier registers (address-generation unit)

```
p0 .. p7       AGU base pointers
m0 .. m7       AGU post-increment / stride modifiers
```

### Vector / accumulator registers

```
v0  .. v15     vector regs (AIE-1: 512-bit; AIE-ML/AIE-2: 1024-bit)
aml0 .. aml7   accumulator regs (widths per generation; TODO)
```

## Operand encoding (M1 family)

### S-slot destination / source

Both `s_rd` and `s_rs` are 4-bit fields indexing into r0..r15. They are
`attach`ed to the scalar register names in `aie_base.sinc`.

### Immediate forms

| Form     | Width | Sign-extension | Field          | Used by             |
|----------|-------|----------------|----------------|---------------------|
| `Imm12`  | 12    | zero           | `s_imm12`      | `EVENT #imm`        |
| `SImm12` | 12    | signed         | `s_imm12_sx`   | `MOVS Rd, #imm`     |
| `BrTarget` | 12 (offset) | signed × 16 | `s_imm12_sx` | `J / JL / JZ / JNZ` |

`BrTarget` resolves to `inst_next + signed(s_imm12) * 16` because the
target address is in 16-byte bundles, not bytes.

## Bundle format (s_format) encoding

| `s_format` | Format name        | Live slots         | Notes |
|-----------|---------------------|--------------------|-------|
| 0         | Scalar-only         | S only             | M1: `NOPS / MOVS / EVENT / DONE` |
| 1         | Flow                | S + CTL            | M1: `J / JL / JZ / JNZ / RET` |
| 2         | Memory              | one of A / B / C   | M2: `LDA / LDB / STA / STB / VLDA / VSTA / PADD` |
| 3..15     | (reserved / TODO)   | —                  | M3+ — multi-slot bundles with V / M ops |

The bundle-format guard is in `aie_aie<gen>.slaspec` (scalar-only) and
in each flow / memory constructor in `aie_flow.sinc` / `aie_memory.sinc`.

## M2 memory-format (s_format = 2) encoding

When `s_format = 2` the bundle dispatches one A/B/C-slot load/store; the
S slot is held at `s_op=0`, `s_rd=0`, `s_rs=0`, `s_imm12=0`. The CTL slot
opcode (`ctl_op` in tok3 bits [27:24]) discriminates which AGU slot is
live and which mnemonic family fires:

| `ctl_op` | Mnemonic family | Active slot | Notes |
|----------|-----------------|-------------|-------|
| 0x4      | LDA / LDA.H / LDA.HS / LDA.B / LDA.BS | A | Word / half / byte loads, signed + unsigned, into scalar regs |
| 0x5      | LDB / LDB.H / LDB.B                   | B | Same as A but via the second load AGU |
| 0x6      | STA / STA.H / STA.B                   | C | Stores to A-bank |
| 0x7      | STB / STB.H                           | C | Stores to B-bank |
| 0x8      | VLDA                                  | A | 256/512/1024-bit vector load (opaque pcodeop) |
| 0x9      | VSTA                                  | C | Vector store |
| 0xA      | PADD                                  | A | Pointer-add helper (no memory traffic) |

### Token 1 (M-slot / A-slot operand layout, `s_format=2`)

| Bits     | Field        | Description |
|----------|--------------|-------------|
| [3:0]    | `a_op_lo`    | A-slot sub-op (0=word, 1=half, 2=byte, 3=half-sign, 4=byte-sign, 5=vector, 6=PADD) |
| [7:4]    | `a_rd` / `a_vd` | A-slot destination (scalar `r0..r15` OR vector `v0..v15`) |
| [10:8]   | `a_pn`       | A-slot pointer base (`p0..p7`) |
| [13:11]  | `a_mn`       | A-slot modifier (`m0..m7`) |
| [15:14]  | `a_mode`     | Addressing mode (0=plain, 1=post-mod, 2=pre-mod, 3=imm-offset) |
| [21:16]  | `a_imm6`     | Signed 6-bit immediate offset (mode 3 only) |
| [23:22]  | `a_sz`       | Access size (0=word, 1=half, 2=byte, 3=vector) |
| [24]     | `a_signext`  | 1=sign-extend on load |
| [31:25]  | `a_rsv`      | Reserved (must be zero) |

### Token 2 (B-slot + C-slot operand layout, `s_format=2`)

| Bits     | Field        | Description |
|----------|--------------|-------------|
| [3:0]    | `b_op_lo`    | B-slot sub-op (same encoding as `a_op_lo`) |
| [7:4]    | `b_rd` / `b_vd` | B-slot destination |
| [10:8]   | `b_pn`       | B-slot pointer base |
| [13:11]  | `b_mn`       | B-slot modifier |
| [15:14]  | `b_mode`     | B-slot addressing mode |
| [19:16]  | `c_op_lo`    | C-slot sub-op (store-side encoding) |
| [23:20]  | `c_rs` / `c_vs` | C-slot source (scalar OR vector) |
| [26:24]  | `c_pn`       | C-slot pointer base |
| [29:27]  | `c_mn`       | C-slot modifier |
| [31:30]  | `c_mode`     | C-slot addressing mode |

### Addressing modes

| `a_mode` / `b_mode` / `c_mode` | Display     | Pointer effect |
|---|---|---|
| 0 | `[pN]`            | no update |
| 1 | `[pN], mK`        | `pN <- pN + mK` after the access |
| 2 | `[pN, mK]`        | `pN <- pN + mK` before the access |
| 3 | `[pN, #imm6]`     | no update; `ea = pN + sext(imm6)` |

### Example memory bundles

```
LDA r3, [p1]    (word load, post-update disabled)
tok0: 0x20000000   # s_format=2, S slot NOP
tok1: 0x00000130   # a_pn=1, a_rd=3, a_op_lo=0, a_sz=0
tok2: 0x00000000   # B/C slots NOP
tok3: 0x04000000   # ctl_op=0x4 (LDA)
```

```
STA.H [p2], r7   (half store, no pointer update)
tok0: 0x20000000   # s_format=2, S slot NOP
tok1: 0x00000000   # A slot NOP
tok2: 0x02710000   # c_op_lo=1, c_rs=7, c_pn=2, c_mode=0
tok3: 0x06000000   # ctl_op=0x6 (STA)
```

## Example encodings

### NOPS (S-slot no-op, scalar-only bundle)

```
tok0: 0x00000000   # s_op=0, s_rd=0, s_rs=0, s_imm12=0, s_format=0
tok1: 0x00000000   # M slot NOP
tok2: 0x00000000   # V slot NOP
tok3: 0x00000000   # A/B/C/CTL all NOP
```

### MOVS r3, r5 (register copy, scalar-only bundle)

```
tok0: bits [31:28]=0      (s_format=0)
      bits [27:16]=0      (s_imm12=0)
      bits [15:12]=5      (s_rs=5  -> r5)
      bits [11:8] =3      (s_rd=3  -> r3)
      bits [7:0]  =0x10   (s_op=0x10 = MOVS Rd,Rs)
```

### J target (flow bundle)

```
tok0: bits [31:28]=1      (s_format=1)
      bits [27:16]=offset (signed; target = inst_next + offset*16)
      bits [15:0] =0
tok1: 0
tok2: 0
tok3: bits [27:24]=0x0    (ctl_op=0 = J)
      bits [31:28]=0      (ctl_cond_rs=r0; unused)
```

## Compaction / variable-width forms

AIE bundles are fixed-width 128 bits. There is no compacted-form encoding
analogous to Intel GPU's `CmptCtrl` bit.

## Bundle / packet structure (VLIW)

Every bundle is bracketed in the lifted p-code by `AieBundleStart()` and
`AieBundleEnd()` opaque calls so downstream analyzers (and the Ghidra
script `AnalyzeAIE.java`) can identify packet boundaries.

## References

See `docs/REFERENCES.md`. Primary sources:

- **AM009** Versal AI Engine Architecture Manual
- **UG1076** Vitis Unified Software Platform — AI Engine Tools
- **UG1079** Versal AI Engine Programming Guide
- `github.com/Xilinx/aie-rt` — AIE runtime library (encoder hints)
- `github.com/Xilinx/aie_api` — AIE C/C++ intrinsic API
- `github.com/Xilinx/mlir-aie` — MLIR encoder (most direct ground truth)
