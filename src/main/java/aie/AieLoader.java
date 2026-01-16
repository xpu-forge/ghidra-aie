package aie;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import ghidra.app.util.bin.ByteProvider;
import ghidra.app.util.opinion.LoadSpec;
import ghidra.app.util.opinion.RawBinaryLoader;

/**
 * Placeholder loader for AMD Xilinx Versal AI Engine (AIE) tile binaries.
 *
 * AIE tile programs are produced by the Vitis AI Engine compiler
 * (aiecompiler / chess-cc) and packaged inside ELF executables targeting
 * the AIE machine. There is no allocated EM_ value for AIE in the public
 * ELF spec at this time, so the standard ELF loader will not recognize
 * AIE binaries automatically — users should import raw with the
 * AIE:LE:32:AIE1 / AIE:LE:32:AIEML / AIE:LE:32:AIE2 language picked
 * manually.
 *
 * This subclass exists so the extension registers an AIE-aware loader
 * entry point; today it offers no opinions beyond the base raw-binary
 * loader. A future revision should sniff the Vitis ELF header layout
 * (e_machine + .text base + .data base) and offer an opinion.
 */
public class AieLoader extends RawBinaryLoader {

    @Override
    public String getName() {
        return "AMD Xilinx AI Engine (raw)";
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) {
        List<LoadSpec> specs = new ArrayList<>();
        return specs;
    }
}
