#!/usr/bin/env python3
"""Offline checks for the submission gate and the literature parsers."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import check_submission  # noqa: E402
import search_literature  # noqa: E402

EXAMPLES = SCRIPT_DIR.parent / "examples"

VSX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<VSXObjects><VSXObject><Name>SS Cyg</Name></VSXObject></VSXObjects>
"""

VSX_EMPTY = """<?xml version="1.0" encoding="UTF-8"?><VSXObjects/>"""

VIZIER_SAMPLE = """#Table\tB/vsx/vsx
#Name: B/vsx/vsx
#Column\tName\t(A30)\tName
----\t---------
SS Cyg\t325.67834
"""

VIZIER_ZERO = """#Table\tB/vsx/vsx
#Name: B/vsx/vsx
#Column\tName\t(A30)\tName
"""

VIZIER_DASH_ONLY = """Name\tRAJ2000
----\t---------
SS Cyg\t325.67834
"""

SIMBAD_SAMPLE = """::data::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

V* SS Cyg | CataclyV*
"""

SIMBAD_ZERO = """::error::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::
No astronomical object found :
"""


def expect(label: str, condition: bool, detail: str = "") -> None:
    if not condition:
        extra = f": {detail}" if detail else ""
        raise SystemExit(f"failed: {label}{extra}")
    print(f"ok {label}")


def finding_text(findings: list[check_submission.Finding]) -> str:
    if not findings:
        return "(none)"
    return ", ".join(f"{item.rule_id}:{item.severity}" for item in findings)


def expect_empty(label: str, findings: list[check_submission.Finding]) -> None:
    expect(label, findings == [], finding_text(findings))


def expect_has(label: str, findings: list[check_submission.Finding], rule_id: str, severity: str = "fail") -> None:
    match = [item for item in findings if item.rule_id == rule_id and item.severity == severity]
    expect(label, bool(match), finding_text(findings))


def expect_raises(label: str, fn) -> None:
    try:
        fn()
    except ValueError:
        print(f"ok {label}")
        return
    raise SystemExit(f"failed: {label}")


def good_packet(directory: Path) -> dict:
    shutil.copy(EXAMPLES / "good-literature.json", directory / "good-literature.json")
    shutil.copy(EXAMPLES / "good-witness.json", directory / "good-witness.json")
    return json.loads((EXAMPLES / "good.json").read_text(encoding="utf-8"))


def main() -> int:
    blank = check_submission.check(EXAMPLES / "blank.json")
    expect_has("blank misses the position", blank, "position_required")
    expect_has("blank misses the witness", blank, "witness_required")

    bad = check_submission.check(EXAMPLES / "bad.json")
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
        expect_has(f"bad includes {rule_id}", bad, rule_id)

    expect_empty("good is clean", check_submission.check(EXAMPLES / "good.json"))
    expect_empty("clean discovery is clean", check_submission.check(EXAMPLES / "discovery-clean.json"))
    expect_empty("cleared discovery is clean", check_submission.check(EXAMPLES / "discovery-cleared.json"))
    expect_has("uncleared hits fail", check_submission.check(EXAMPLES / "prior-hits.json"), "prior_hits")
    expect_has("down search blocks a discovery", check_submission.check(EXAMPLES / "discovery-blocked.json"), "literature_down")

    obligations = check_submission.load_obligations()
    for row in obligations["surveys"]:
        expect(f"bibcode {row['key']}", bool(check_submission.BIBCODE.fullmatch(row["bibcode"])), row["bibcode"])

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        star = packet["stars"][0]
        star["surveys_used"] = ["ATLAS online data"]
        star["references"] = [{"bibcode": "2018PASP..130f4505T"}]
        star["survey_ids"] = {"ATLAS": "ATLAS-FIXTURE"}
        witness = json.loads((base / "good-witness.json").read_text(encoding="utf-8"))
        witness["bibcodes_checked"] = ["2018PASP..130f4505T"]
        (base / "good-witness.json").write_text(json.dumps(witness), encoding="utf-8")
        expect_empty("ATLAS alias passes", check_submission.check_packet(packet, base))

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        star = packet["stars"][0]
        star["surveys_used"] = ["ZTF", "OGLE"]
        star["survey_ids"] = {"ZTF": "ZTF J214243.00+433509.6"}
        ogle = check_submission.check_packet(packet, base)
        expect_has("unknown survey fails", ogle, "survey_unknown", "fail")
        expect_has("unknown survey still needs an id", ogle, "survey_id")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        packet["stars"][0]["passband"] = "CR"
        expect_has("CR needs an airmass check", check_submission.check_packet(packet, base), "unfiltered_airmass")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        star = packet["stars"][0]
        star["min_is_amplitude"] = True
        star["min_mag"] = 0.4
        amplitude = check_submission.check_packet(packet, base)
        expect("amplitude is not a magnitude range", all(item.rule_id != "mag_order" for item in amplitude), finding_text(amplitude))

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        packet["stars"][0]["ra_deg"] = True
        expect_has("boolean coordinate fails", check_submission.check_packet(packet, base), "position_required")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        packet["open_drafts"] = -1
        expect_has("negative draft count fails", check_submission.check_packet(packet, base), "draft_cap")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        packet["stars"][0]["ra_deg"] = 326.679
        expect_has("literature position must match", check_submission.check_packet(packet, base), "literature_position")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = good_packet(base)
        literature = json.loads((base / "good-literature.json").read_text(encoding="utf-8"))
        literature["services"] = []
        (base / "good-literature.json").write_text(json.dumps(literature), encoding="utf-8")
        expect_has("empty services fail closed", check_submission.check_packet(packet, base), "literature_incomplete")

    expect("VSX parser", search_literature.parse_vsx_xml(VSX_SAMPLE) == ["SS Cyg"])
    expect("VSX empty cone", search_literature.parse_vsx_xml(VSX_EMPTY) == [])
    expect_raises("VSX html root", lambda: search_literature.parse_vsx_xml('<?xml version="1.0"?><html></html>'))
    expect_raises("VSX bad root", lambda: search_literature.parse_vsx_xml("<oops/>"))

    expect(
        "VizieR parser",
        search_literature.parse_vizier_tsv(VIZIER_SAMPLE, expected_source="B/vsx/vsx", expected_column="Name") == ["SS Cyg"],
    )
    expect("VizieR zero hits", search_literature.parse_vizier_tsv(VIZIER_ZERO, expected_source="B/vsx/vsx", expected_column="Name") == [])
    expect_raises("VizieR dash without a table", lambda: search_literature.parse_vizier_tsv(VIZIER_DASH_ONLY))
    expect_raises("VizieR html", lambda: search_literature.parse_vizier_tsv("<html><body>\n----\nSS Cyg\n</body></html>"))
    expect_raises("VizieR error", lambda: search_literature.parse_vizier_tsv("#Table\nError=boom\n"))

    expect("SIMBAD parser", search_literature.parse_simbad(SIMBAD_SAMPLE) == ["V* SS Cyg"])
    expect("SIMBAD zero hits", search_literature.parse_simbad(SIMBAD_ZERO) == [])
    expect_raises("SIMBAD html", lambda: search_literature.parse_simbad("<html><body>no</body></html>"))
    expect_raises("SIMBAD empty", lambda: search_literature.parse_simbad(""))
    expect_raises("SIMBAD command error", lambda: search_literature.parse_simbad("::error::\ncommand error\n"))
    expect_raises("SIMBAD missing data", lambda: search_literature.parse_simbad("script finished\n"))

    original_fetch = search_literature.fetch
    original_urlopen = urllib.request.urlopen
    try:
        search_literature.fetch = lambda url: (200, '<?xml version="1.0"?><html></html>')
        vsx_down = search_literature.query_vsx(10, 10, 5)
        expect("bad VSX xml is down", vsx_down["status"] == "down", vsx_down["note"])

        search_literature.fetch = lambda url: (200, '<?xml version="1.0" encoding="UTF-8"?><VSXObjects/>')
        vsx_zero = search_literature.query_vsx(10, 10, 5)
        expect("empty VSX cone is zero", vsx_zero["status"] == "ok" and vsx_zero["hits"] == 0, finding_text([]))

        search_literature.fetch = lambda url: (200, "<html><body>no</body></html>")
        simbad_down = search_literature.query_simbad(10, 10, 5)
        expect("SIMBAD html is down", simbad_down["status"] == "down", simbad_down["note"])

        search_literature.fetch = lambda url: (200, VIZIER_ZERO)
        vizier_zero = search_literature.query_vizier("VizieR VSX", "B/vsx/vsx", "Name", 10, 10, 5)
        expect("empty VizieR table is zero", vizier_zero["status"] == "ok" and vizier_zero["hits"] == 0, vizier_zero["note"])

        def timed_out(request, timeout=40):
            raise TimeoutError("timed out")

        search_literature.fetch = original_fetch
        urllib.request.urlopen = timed_out
        code, body = search_literature.fetch("https://vsx.aavso.org/")
        expect("fetch timeout is a failed query", code == 0 and "timed out" in body, body)
    finally:
        search_literature.fetch = original_fetch
        urllib.request.urlopen = original_urlopen

    print("self_test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
