"""Per-generation MAC dtype attach split — regression coverage.

The AMD Versal AI Engine ISA exposes 7 vector data-type codes (0..6) in
``v_dtype``.  Which codes name a real MAC path is generation-specific:

* AIE-1   : INT16, INT32, FP32, CINT16, CINT32  (no INT8, no BF16)
* AIE-ML  : INT8, INT16, INT32, BF16, CINT16, CINT32  (no wide FP32)
* AIE-2   : full matrix — every non-reserved code is wired

Earlier the attach lived in the shared ``aie_base.sinc`` (mega-table); we
now split it into per-generation
``aie_<gen>_ext.sinc`` files that are ``@include``-ed only by their owning
slaspec.  These tests confirm the split holds and that a dtype combo only
valid on AIE-2 does not decode the same way on AIE-1 / AIE-ML.
"""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
LANG_DIR = REPO_ROOT / "data" / "languages"

# Expected per-gen attach: (slot, expected_token).  RSV_* tokens flag
# v_dtype codes that the generation's silicon does not implement; they
# render deterministically so cross-gen contamination is grep-able.
EXPECTED_ATTACH = {
    "aie1": [
        "RSV_AIE1_I8",   # 0
        "I16",           # 1
        "I32",           # 2
        "RSV_AIE1_BF16", # 3
        "FP32",          # 4
        "CI16",          # 5
        "CI32",          # 6
        "RSV7",          # 7
    ],
    "aieml": [
        "I8",            # 0
        "I16",           # 1
        "I32",           # 2
        "BF16",          # 3
        "RSV_AIEML_FP32",# 4 — AIE-ML drops wide FP32 vector MAC
        "CI16",          # 5
        "CI32",          # 6
        "RSV7",          # 7
    ],
    "aie2": [
        "I8",            # 0
        "I16",           # 1
        "I32",           # 2
        "BF16",          # 3
        "FP32",          # 4
        "CI16",          # 5
        "CI32",          # 6
        "RSV7",          # 7
    ],
}


def _parse_attach_v_dtype(text: str):
    """Extract the 8-element list inside ``attach names [ v_dtype ] [ ... ]``."""
    lower = text
    marker = "attach names [ v_dtype ] ["
    idx = lower.find(marker)
    if idx < 0:
        return None
    end = lower.find("]", idx + len(marker))
    body = lower[idx + len(marker):end]
    # Strip line comments and split on whitespace; tokens are quoted strings.
    tokens = []
    for line in body.splitlines():
        stripped = line.split("#", 1)[0].strip()
        for raw in stripped.split():
            tokens.append(raw.strip().strip('"'))
    return [t for t in tokens if t]


@pytest.mark.parametrize("gen", ["aie1", "aieml", "aie2"])
def test_per_gen_ext_sinc_exists(gen):
    """Each generation has its own ``aie_<gen>_ext.sinc`` extension file."""
    path = LANG_DIR / f"aie_{gen}_ext.sinc"
    assert path.exists(), f"missing per-gen extension: {path}"


@pytest.mark.parametrize("gen", ["aie1", "aieml", "aie2"])
def test_per_gen_attach_matches_expected(gen):
    """Each ``aie_<gen>_ext.sinc`` carries the expected ``v_dtype`` attach."""
    path = LANG_DIR / f"aie_{gen}_ext.sinc"
    parsed = _parse_attach_v_dtype(path.read_text())
    assert parsed is not None, f"no attach names [ v_dtype ] in {path}"
    assert parsed == EXPECTED_ATTACH[gen], (
        f"attach mismatch for {gen}: got {parsed}, "
        f"expected {EXPECTED_ATTACH[gen]}"
    )


def test_shared_base_has_no_global_dtype_attach():
    """``aie_base.sinc`` must no longer carry a global ``v_dtype`` attach.

    The split lives in per-gen ``_ext.sinc`` files; a stray global attach
    in the base would shadow the per-gen ones and silently re-introduce
    the mega-table that bit us in Phase 2.  We inspect every non-comment
    line so the documentation cross-reference comment block in
    ``aie_base.sinc`` doesn't trip the check.
    """
    base = (LANG_DIR / "aie_base.sinc").read_text()
    for line_no, line in enumerate(base.splitlines(), start=1):
        code = line.split("#", 1)[0]
        assert "attach names [ v_dtype ]" not in code, (
            f"aie_base.sinc:{line_no} still contains a live attach for "
            f"v_dtype; the per-gen split must live exclusively in "
            f"aie_<gen>_ext.sinc"
        )


@pytest.mark.parametrize("gen", ["aie1", "aieml", "aie2"])
def test_slaspec_includes_per_gen_ext(gen):
    """Each variant's slaspec ``@include``s its matching ``_ext.sinc``."""
    slaspec = (LANG_DIR / f"aie_{gen}.slaspec").read_text()
    assert f'@include "aie_{gen}_ext.sinc"' in slaspec, (
        f"aie_{gen}.slaspec must @include aie_{gen}_ext.sinc"
    )


def test_aie2_only_fp32_does_not_decode_on_aieml():
    """A dtype combo only valid on AIE-2 must not match AIE-ML's table.

    v_dtype = 4 names FP32 on AIE-1 and AIE-2.  AIE-ML drops wide FP32
    vector MAC and uses BF16 as its narrow-float surface, so the AIE-ML
    attach renders v_dtype=4 as the placeholder ``RSV_AIEML_FP32`` — a
    deterministic grep-able tag that proves the per-gen split is wired.
    """
    aieml = _parse_attach_v_dtype((LANG_DIR / "aie_aieml_ext.sinc").read_text())
    aie2 = _parse_attach_v_dtype((LANG_DIR / "aie_aie2_ext.sinc").read_text())
    assert aieml[4].startswith("RSV_AIEML"), (
        f"AIE-ML v_dtype=4 should be a reserved tag, got {aieml[4]!r}"
    )
    assert aie2[4] == "FP32", (
        f"AIE-2 v_dtype=4 should render FP32, got {aie2[4]!r}"
    )
    assert aieml[4] != aie2[4], (
        "FP32 must not decode identically on AIE-ML and AIE-2; the per-gen "
        "dtype attach split is the regression hook for cross-gen leakage."
    )


def test_aie1_lacks_int8_and_bf16_paths():
    """AIE-1 silicon has no INT8 or BF16 MAC paths; both must be RSV tags."""
    aie1 = _parse_attach_v_dtype((LANG_DIR / "aie_aie1_ext.sinc").read_text())
    assert aie1[0].startswith("RSV_AIE1"), (
        f"AIE-1 v_dtype=0 (INT8) should be a reserved tag, got {aie1[0]!r}"
    )
    assert aie1[3].startswith("RSV_AIE1"), (
        f"AIE-1 v_dtype=3 (BF16) should be a reserved tag, got {aie1[3]!r}"
    )
    # And the same codes are real MAC paths on AIE-ML / AIE-2:
    aieml = _parse_attach_v_dtype((LANG_DIR / "aie_aieml_ext.sinc").read_text())
    aie2 = _parse_attach_v_dtype((LANG_DIR / "aie_aie2_ext.sinc").read_text())
    assert aieml[0] == "I8"
    assert aieml[3] == "BF16"
    assert aie2[0] == "I8"
    assert aie2[3] == "BF16"
