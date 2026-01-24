// AIE Master Analysis Script.
// Runs the AIE analysis scripts in sequence for a tile binary.
//
// Usage: Run from Ghidra Script Manager after loading an AIE tile ELF or
// raw VLIW stream.
//
// @category AIE
// @keybinding
// @menupath Analysis.AIE.Analyze All

import ghidra.app.script.GhidraScript;

public class AnalyzeAIE extends GhidraScript {

    @Override
    protected void run() throws Exception {
        println("=== AIE Comprehensive Analysis ===");
        println("Program: " + currentProgram.getName());
        println("Processor: " + currentProgram.getLanguage().getProcessor());
        println("Variant: " + currentProgram.getLanguage()
            .getLanguageDescription().getVariant());
        println("");

        // 1. Force-disassemble at 16-byte bundle alignment so we catch code
        //    not reachable via static flow (DMA-loaded kernels, jump tables).
        println("--- Phase 1: Force Disassembly ---");
        runScript("DisassembleAll");

        // 2. Print disassembly listing + decompiler output for sanity.
        println("");
        println("--- Phase 2: Decompile Test ---");
        runScript("DecompileTest");

        // 3. Dump any unknown bundles so the iteration playbook can pick
        //    them up.
        println("");
        println("--- Phase 3: Dump Unknown Bundles ---");
        runScript("DumpUnknown");

        println("");
        println("=== AIE Analysis Complete ===");
    }
}
