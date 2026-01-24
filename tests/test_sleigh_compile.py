"""Verify the AIE SLEIGH module compiles cleanly under Ghidra 12.x."""

import subprocess


def test_sleigh_compiles_cleanly(ghidra_install_dir, sleigh_languages_dir):
    """`sleigh -a data/languages` must report '3 languages successfully compiled'.

    The AIE module ships three variants (AIE-1, AIE-ML, AIE-2) and any
    SLEIGH error blocks Ghidra from loading the language.
    """
    result = subprocess.run(
        [
            str(ghidra_install_dir / "support" / "sleigh"),
            "-a",
            str(sleigh_languages_dir),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, (
        f"sleigh -a failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    assert "3 languages successfully compiled" in result.stdout, (
        f"unexpected sleigh output:\n{result.stdout}"
    )
