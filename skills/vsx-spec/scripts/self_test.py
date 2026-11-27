#!/usr/bin/env python3
"""Offline checks for the submission gate and the literature parsers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import check_submission  # noqa: E402
import search_literature  # noqa: E402

EXAMPLES = SCRIPT_DIR.parent / "examples"

VSX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<VSXObjects><VSXObject><Name>SS Cyg</Name></VSXObject></VSXObjects>
"""

VIZIER_SAMPLE = """#Table	B_vsx_vsx:
Name	RAJ2000
 	deg
----	---------
SS Cyg	325.67834
"""

SIMBAD_SAMPLE = """::data::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

V* SS Cyg | CataclyV*
"""


def rule_ids(path: Path, severity: str | None = None) -> set[str]:
    findings = check_submission.check(path)
    if severity is None:
        return {item.rule_id for item in findings}
    return {item.rule_id for item in findings if item.severity == severity}


def expect(label: str, condition: bool) -> None:
    if not condition:
        raise SystemExit(f"failed: {label}")
    print(f"ok {label}")


def main() -> int:
    blank = rule_ids(EXAMPLES / "blank.json", "fail")
    expect("blank misses the position", "position_required" in blank)
    expect("blank misses the witness", "witness_required" in blank)

    bad = rule_ids(EXAMPLES / "bad.json", "fail")
    for rule_id in (
        "one_star_until_approved",
        "draft_cap",
        "survey_bibcode",
        "remark_phrase",
        "remark_dash",
        "plot_forbidden",
        "mag_order",
        "staff_mail",
        "literature_required",
    ):
        expect(f"bad includes {rule_id}", rule_id in bad)

    good = check_submission.check(EXAMPLES / "good.json")
    good_fails = [item for item in good if item.severity == "fail"]
    expect("good has no failures", not good_fails)
    if good_fails:
        print(json.dumps([item.__dict__ for item in good_fails], indent=2))

    blocked = rule_ids(EXAMPLES / "discovery-blocked.json", "fail")
    expect("down search blocks a discovery", "literature_down" in blocked)

    expect("VSX parser", search_literature.parse_vsx_xml(VSX_SAMPLE) == ["SS Cyg"])
    expect("VizieR parser", search_literature.parse_vizier_tsv(VIZIER_SAMPLE) == ["SS Cyg"])
    expect("SIMBAD parser", search_literature.parse_simbad(SIMBAD_SAMPLE) == ["V* SS Cyg"])
    print("self_test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
