// Collect unknown/unrecognized opcodes from AIE disassembly and dump them to
// /tmp/ghidra_unknown_aie.txt for analysis.
// AIE instructions are 128-bit (16 bytes) VLIW bundles.
//
// @category AIE
// @keybinding
// @menupath Analysis.AIE.Dump Unknown

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.Memory;
import java.io.*;

public class DumpUnknown extends GhidraScript {

    @Override
    protected void run() throws Exception {
        String outPath = "/tmp/ghidra_unknown_aie.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(outPath));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);

        int total = 0, unknown = 0;
        java.util.Map<String, Integer> opcodes = new java.util.TreeMap<>();

        pw.println("Program: " + currentProgram.getName());
        pw.println("Language: " + currentProgram.getLanguageID());
        pw.println("");

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            total++;
            String mnemonic = instr.getMnemonicString();

            if ("UNKNOWN".equals(mnemonic) || "??".equals(mnemonic) ||
                (mnemonic != null && mnemonic.startsWith("UNKNOWN"))) {
                unknown++;
                try {
                    // AIE bundles are 128-bit (16 bytes)
                    int instrLen = instr.getLength();
                    int readLen = Math.min(instrLen > 0 ? instrLen : 16, 16);
                    byte[] bytes = new byte[readLen];
                    memory.getBytes(instr.getAddress(), bytes);

                    // Key on first 4 bytes (tok0 — S slot + format)
                    StringBuilder keyBuilder = new StringBuilder();
                    for (int i = 0; i < Math.min(readLen, 4); i++) {
                        keyBuilder.append(String.format("%02X", bytes[i] & 0xFF));
                    }
                    String key = keyBuilder.toString();
                    opcodes.merge(key, 1, Integer::sum);

                    // Write full bundle bytes for inspection
                    StringBuilder hexAll = new StringBuilder();
                    for (int i = 0; i < readLen; i++) {
                        hexAll.append(String.format("%02X ", bytes[i] & 0xFF));
                    }
                    pw.println("  " + instr.getAddress() + ": " + hexAll.toString().trim());
                } catch (Exception e) {
                    pw.println("  " + instr.getAddress() + ": (read error)");
                }
            }
        }

        pw.println("");
        pw.println("Total: " + total + " bundles, " + unknown + " UNKNOWN");
        pw.println("");
        pw.println("UNKNOWN bundle patterns (first 4 bytes / tok0):");
        for (var entry : opcodes.entrySet()) {
            pw.println("  " + entry.getValue() + "x " + entry.getKey());
        }

        pw.close();
        println("Unknown analysis written to " + outPath);
        println("Total: " + total + " bundles, " + unknown + " UNKNOWN");
    }
}
