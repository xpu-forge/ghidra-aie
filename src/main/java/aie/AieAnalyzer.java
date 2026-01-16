package aie;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalysisPriority;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSetView;
import ghidra.program.model.listing.BookmarkManager;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.listing.Program;
import ghidra.util.Msg;
import ghidra.util.task.TaskMonitor;

/**
 * Analyzer for AMD Xilinx Versal AI Engine (AIE / AIE-ML / AIE-2) binaries.
 *
 * Adds two passes on top of the base SLEIGH disassembly:
 *
 *   1. Identifies runs of bundles whose vector slot is a *MAC mnemonic
 *      (VMAC / VMAC_BF16 / VMAC_I8 / VMAC_FP32 / MAC) and tags them with
 *      a "MAC pipeline" bookmark. AIE kernels almost always issue MAC
 *      sequences of 4-32 bundles to keep the systolic accumulator fed,
 *      so this is a useful first-cut "this is a compute loop" annotator.
 *
 *   2. Logs the variant we're attached to so users can confirm the right
 *      slaspec is in use.
 *
 * Everything else (DMA descriptor parsing, lock/event flow, cascade-stream
 * tracking, etc.) is left for follow-on work as the SLEIGH operand
 * encodings get filled in.
 */
public class AieAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "AIE Analysis";
    private static final String DESCRIPTION =
        "AMD Xilinx Versal AI Engine analyzer. Flags MAC-bundle runs as " +
        "'MAC pipeline' bookmarks and logs the active variant. Operand " +
        "encodings are still scaffolds; deeper analysis arrives as the " +
        "SLEIGH spec is refined against AM009 / UG1076 source material.";

    private static final String BOOKMARK_CATEGORY = "AIE MAC Pipeline";
    private static final int MIN_MAC_RUN = 4;

    public AieAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.INSTRUCTION_ANALYZER);
        setDefaultEnablement(true);
        setPriority(AnalysisPriority.DISASSEMBLY.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.equalsIgnoreCase("AIE");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {
        String variant = program.getLanguage().getLanguageDescription().getVariant();
        String header = "AIE analyzer: variant=" + variant;
        log.appendMsg(header);
        Msg.info(this, header);

        Listing listing = program.getListing();
        BookmarkManager bm = program.getBookmarkManager();

        Address runStart = null;
        int runLen = 0;
        int totalRuns = 0;

        InstructionIterator it = listing.getInstructions(set, true);
        while (it.hasNext() && !monitor.isCancelled()) {
            Instruction insn = it.next();
            if (isMacBundle(insn)) {
                if (runStart == null) {
                    runStart = insn.getAddress();
                }
                runLen++;
            } else {
                if (runLen >= MIN_MAC_RUN && runStart != null) {
                    bm.setBookmark(runStart, "Analysis", BOOKMARK_CATEGORY,
                        "MAC pipeline run (" + runLen + " bundles)");
                    totalRuns++;
                }
                runStart = null;
                runLen = 0;
            }
        }
        if (runLen >= MIN_MAC_RUN && runStart != null) {
            bm.setBookmark(runStart, "Analysis", BOOKMARK_CATEGORY,
                "MAC pipeline run (" + runLen + " bundles)");
            totalRuns++;
        }

        if (totalRuns > 0) {
            log.appendMsg("AIE analyzer: tagged " + totalRuns + " MAC-pipeline run(s)");
        }
        return true;
    }

    /**
     * Returns true when the given instruction's textual representation contains
     * an AIE MAC mnemonic in any slot. We match on mnemonic text rather than
     * pcode because the underlying pcodeops (AieVMac etc.) are still scaffolds
     * — once the SLEIGH spec emits real pcode, this should be reworked to look
     * at PcodeOp.CALLOTHER targets directly.
     */
    private boolean isMacBundle(Instruction insn) {
        String repr = insn.toString();
        if (repr == null) {
            return false;
        }
        return repr.contains("VMAC")
            || repr.contains("MAC ")
            || repr.contains(" MAC")
            || repr.contains("VMAC_BF16")
            || repr.contains("VMAC_I8")
            || repr.contains("VMAC_FP32");
    }
}
