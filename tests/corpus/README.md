# AIE regression corpus

This directory holds raw 16-byte-bundle AIE tile binaries used by
`scripts/decode_coverage.py` and `scripts/opcode_frequency.py`.

The corpus is empty at the M1 milestone. To populate it:

1. Build a small AIE kernel under Vitis (`xchesscc -S`).
2. Extract the `.text` of the AIE tile ELF (`llvm-objcopy -O binary
   --only-section=.text kernel.elf kernel_aie.bin`).
3. Drop the `.bin` here. Each file should be a multiple of 16 bytes.

Run `python3 scripts/decode_coverage.py tests/corpus/` to see the M1
decode rate climb as topic .sinc files are populated.
