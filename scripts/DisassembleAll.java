// Force disassembly of every address in executable blocks at 16-byte
// boundaries. AIE bundles are 128-bit (16-byte) and aligned to 16 bytes,
// so we attempt disassembly at every 16-byte address to catch code that
// isn't reachable via normal flow analysis (DMA-loaded kernels, jump
// tables, etc).
//
// @category AIE
// @keybinding
// @menupath Analysis.AIE.Disassemble All

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.address.*;

public class DisassembleAll extends GhidraScript {

    @Override
    protected void run() throws Exception {
        Memory memory = currentProgram.getMemory();
        int disCount = 0;

        for (MemoryBlock block : memory.getBlocks()) {
            if (monitor.isCancelled()) break;
            if (!block.isExecute() || !block.isInitialized()) continue;

            Address start = block.getStart();
            Address end = block.getEnd();
            long size = block.getSize();

            println("Force-disassembling: " + block.getName() +
                    " [" + start + " - " + end + "] (" + size + " bytes)");

            // Align to 16-byte boundary (AIE bundle stride)
            Address addr = start;
            long offset = addr.getOffset();
            if (offset % 16 != 0) {
                addr = addr.add(16 - (offset % 16));
            }

            while (addr.compareTo(end) <= 0) {
                if (monitor.isCancelled()) break;

                Instruction existing = getInstructionAt(addr);
                if (existing == null) {
                    try {
                        disassemble(addr);
                        disCount++;
                    } catch (Exception e) {
                        // skip addresses that fail to disassemble
                    }
                }
                try {
                    addr = addr.add(16);
                } catch (Exception e) {
                    break;
                }
            }
        }

        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            total++;
            if ("UNKNOWN".equals(instr.getMnemonicString())) unknown++;
        }

        println("Force disassembly touched " + disCount + " new address(es)");
        println("Total: " + total + " bundles, " + unknown + " UNKNOWN");
    }
}
