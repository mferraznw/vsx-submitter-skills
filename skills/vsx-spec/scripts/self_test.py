#!/usr/bin/env python3
"""Offline checks for the submission gate and the literature parsers."""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import check_submission  # noqa: E402
import search_literature  # noqa: E402

EXAMPLES = SCRIPT_DIR.parent / "examples"
COVERED: set[str] = set()

VSX_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<VSXObjects><VSXObject><Name>SS Cyg</Name></VSXObject></VSXObjects>
"""

VSX_EMPTY = """<?xml version="1.0" encoding="UTF-8"?><VSXObjects/>"""

VSX_BLANK_NAME = """<?xml version="1.0" encoding="UTF-8"?>
<VSXObjects><VSXObject><Name></Name></VSXObject></VSXObjects>
"""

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

ATLAS_HIT = """#Table\tJ/AJ/156/241/table4
#Name: J/AJ/156/241/table4
#Column\tATOID\t(A17)\tATOID
#Column\tClass\t(A10)\tClass
----\t-----
J275.5767-14.6056\tdubious
"""

SIMBAD_SAMPLE = """::data::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

V* SS Cyg | CataclyV*
"""

SIMBAD_ZERO = """::error::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::
No astronomical object found :
"""

SIMBAD_BLANK = """::data::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

 | Galaxy
"""

SPARE_BIBCODE = "1999AJ....117.1234Q"
CRTS_BIBCODE = "2009ApJ...696..870D"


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
    COVERED.add(rule_id)


def expect_only(label: str, findings: list[check_submission.Finding], rule_id: str, severity: str = "fail") -> None:
    expect_has(label, findings, rule_id, severity)
    extra = [item for item in findings if not (item.rule_id == rule_id and item.severity == severity)]
    expect(f"{label} has no other finding", extra == [], finding_text(findings))


def expect_absent(label: str, findings: list[check_submission.Finding], rule_id: str) -> None:
    match = [item for item in findings if item.rule_id == rule_id]
    expect(label, not match, finding_text(findings))


def expect_raises(label: str, fn) -> None:
    try:
        fn()
    except ValueError:
        print(f"ok {label}")
        return
    raise SystemExit(f"failed: {label}")


def refresh(directory: Path, packet: dict) -> None:
    names: list[str] = []
    if isinstance(packet.get("literature_file"), str):
        names.append(packet["literature_file"])
    for star in packet.get("stars") or []:
        if isinstance(star, dict) and isinstance(star.get("literature_file"), str):
            names.append(star["literature_file"])
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    for name in names:
        path = directory / name
        data = json.loads(path.read_text(encoding="utf-8"))
        data["queried_at"] = stamp
        path.write_text(json.dumps(data), encoding="utf-8")


def stage_example(directory: Path, name: str) -> dict:
    packet = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
    files: set[str] = set()

    def collect(obj: object) -> None:
        if isinstance(obj, dict):
            for key in ("literature_file", "witness_file"):
                value = obj.get(key)
                if isinstance(value, str) and value.strip():
                    files.add(value)
            for value in obj.values():
                if isinstance(value, list):
                    for item in value:
                        collect(item)

    collect(packet)
    for filename in files:
        shutil.copy(EXAMPLES / filename, directory / filename)
    refresh(directory, packet)
    return packet


def check_ready(edit=None, example: str = "good.json") -> list[check_submission.Finding]:
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = stage_example(base, example)
        if edit is not None:
            edit(packet, base)
        return check_submission.check_packet(packet, base)


def star_update(**kwargs):
    def edit(packet, base):
        packet["stars"][0].update(kwargs)

    return edit


def star_pop(*keys):
    def edit(packet, base):
        for key in keys:
            packet["stars"][0].pop(key, None)

    return edit


def packet_update(**kwargs):
    def edit(packet, base):
        packet.update(kwargs)

    return edit


def packet_pop(*keys):
    def edit(packet, base):
        for key in keys:
            packet.pop(key, None)

    return edit


def chain(*edits):
    def edit(packet, base):
        for item in edits:
            item(packet, base)

    return edit


def lit_update(**kwargs):
    def edit(packet, base):
        path = base / packet["literature_file"]
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(kwargs)
        path.write_text(json.dumps(data), encoding="utf-8")

    return edit


def service_down(name: str):
    def edit(packet, base):
        path = base / packet["literature_file"]
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data["services"]:
            if item["name"] == name:
                item["status"] = "down"
                item["hits"] = 0
                item["names"] = []
                item["types"] = []
        path.write_text(json.dumps(data), encoding="utf-8")

    return edit


def witness_update(**kwargs):
    def edit(packet, base):
        path = base / packet["witness_file"]
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(kwargs)
        path.write_text(json.dumps(data), encoding="utf-8")

    return edit


def drop_jd_keep_phase(packet, base):
    drop_role("jd")(packet, base)
    witness_update(plot="phase.png")(packet, base)


def drop_role(role: str):
    def edit(packet, base):
        star = packet["stars"][0]
        star["plots"] = [plot for plot in star["plots"] if plot.get("role") != role]

    return edit


def add_plot(plot: dict):
    def edit(packet, base):
        packet["stars"][0]["plots"].append(plot)

    return edit


def ra_out_of_range(packet, base):
    packet["stars"][0]["ra_deg"] = 400
    path = base / packet["literature_file"]
    data = json.loads(path.read_text(encoding="utf-8"))
    data["ra_deg"] = 400
    path.write_text(json.dumps(data), encoding="utf-8")


def wrap_position(packet, base):
    packet["stars"][0]["ra_deg"] = 0.0002
    path = base / packet["literature_file"]
    data = json.loads(path.read_text(encoding="utf-8"))
    data["ra_deg"] = 359.9998
    path.write_text(json.dumps(data), encoding="utf-8")


def duplicate_star(packet, base):
    packet["submitter_status"] = "returning"
    packet["stars"].append(json.loads(json.dumps(packet["stars"][0])))


def css_survey(packet, base):
    star = packet["stars"][0]
    star["surveys_used"] = ["CSS"]
    star["survey_ids"] = {"CSS": "CSS-1"}
    star["references"] = [{"bibcode": CRTS_BIBCODE}]


def two_unknown(packet, base):
    star = packet["stars"][0]
    star["surveys_used"] = ["FOO", "BAR"]
    star["survey_ids"] = {"FOO": "1", "BAR": "2"}
    star["references"] = [{"bibcode": SPARE_BIBCODE}]


def vizier_header(table: str, column: str, type_column: str | None = None) -> str:
    lines = [f"#Table\t{table}", f"#Name: {table}", f"#Column\t{column}\t(A)\t{column}"]
    if type_column:
        lines.append(f"#Column\t{type_column}\t(A)\t{type_column}")
    return "\n".join(lines) + "\n"


def main() -> int:
    blank = check_submission.check(EXAMPLES / "blank.json")
    expect_has("blank misses the position", blank, "position_required")
    expect_has("blank misses the witness", blank, "witness_required")

    bad = check_submission.check(EXAMPLES / "bad.json")
    for rule_id, severity in (
        ("one_star_until_approved", "fail"),
        ("draft_cap", "fail"),
        ("survey_bibcode", "fail"),
        ("remark_phrase", "fail"),
        ("remark_dash", "warn"),
        ("plot_forbidden", "fail"),
        ("mag_order", "fail"),
        ("staff_mail", "fail"),
        ("literature_required", "fail"),
    ):
        expect_has(f"bad includes {rule_id}", bad, rule_id, severity)
    dash = [item for item in bad if item.rule_id == "remark_dash"]
    expect("bad dash warns", bool(dash) and all(item.severity == "warn" for item in dash), finding_text(bad))

    expect_empty("good is clean", check_ready())
    expect_empty("clean discovery is clean", check_ready(example="discovery-clean.json"))
    expect_empty("cleared discovery is clean", check_ready(example="discovery-cleared.json"))
    expect_only("uncleared hits fail", check_ready(example="prior-hits.json"), "prior_hits")
    expect_only("down search blocks a discovery", check_ready(example="discovery-blocked.json"), "literature_down")

    obligations = check_submission.load_obligations()
    expect("sixteen survey rows", len(obligations["surveys"]) == 16, str(len(obligations["surveys"])))
    for row in obligations["surveys"]:
        expect(f"bibcode {row['key']}", bool(check_submission.BIBCODE.fullmatch(row["bibcode"])), row["bibcode"])
    tables = {row.get("table") for row in obligations["literature_services"]}
    expect("ATLAS table is required", "J/AJ/156/241/table4" in tables)
    expect("Gaia DR3 variable table is required", "I/358/varisum" in tables)
    expect("required_services is gone", "required_services" not in obligations)
    expect("cyan is not unfiltered", "c" not in obligations["unfiltered_passbands"])
    expect("CR stays unfiltered", "CR" in obligations["unfiltered_passbands"])
    expect(
        "default radius comes from the pack",
        search_literature.default_radius() == obligations["pack"]["min_radius_arcsec"],
    )

    expect_empty("a later week does not block a new submitter", check_ready(packet_update(submitted_this_week=2)))
    expect_only("an unapproved filing blocks a new submitter", check_ready(packet_update(unapproved_submissions=1)), "one_star_until_approved")
    expect_only("a missing unapproved count blocks a new submitter", check_ready(packet_pop("unapproved_submissions")), "one_star_until_approved")
    week_full = check_ready(packet_update(submitted_this_week=5))
    expect_only("weekly cap includes this packet", week_full, "weekly_cap")

    expect_empty("null period with a JD plot passes", check_ready(star_update(period_days=None)))
    expect_empty("Gaia DR3 still passes", check_ready(star_update(position_catalog="Gaia DR3")))
    expect_empty("Gaia EDR3 passes", check_ready(star_update(position_catalog="Gaia EDR3")))
    expect_empty("Gaia DR10 passes", check_ready(star_update(position_catalog="Gaia DR10")))
    expect_empty("a named non-Gaia catalog passes", check_ready(star_update(in_gaia=False, position_catalog="UCAC4")))
    expect_empty("lowercase cr is not the unfiltered list", check_ready(star_update(passband="cr")))
    expect_empty("ATLAS cyan is not the unfiltered list", check_ready(star_update(passband="c")))
    expect_empty(
        "an amplitude with its own passband passes",
        check_ready(star_update(min_is_amplitude=True, min_mag=0.4, amplitude_passband="V")),
    )
    expect_empty(
        "historical_exception true admits a globular-cluster star",
        check_ready(star_update(object_class="globular-cluster", historical_exception=True)),
    )
    expect_empty(
        "campaign_exception true admits an extragalactic star",
        check_ready(star_update(object_class="extragalactic", campaign_exception=True)),
    )
    expect_empty("a digit range is not a dash break", check_ready(star_update(remarks="The range is 12.3 \u2013 12.9 in V.")))
    expect_empty("RA wrap within tolerance passes", check_ready(wrap_position))
    expect_empty("the old staff key is not a mail flag", check_ready(packet_update(contacted_staff=True)))
    expect_only("duplicate stars fail", check_ready(duplicate_star), "duplicate_star")

    singles = (
        ("coordinates outside the sky", "position_range", "fail", ra_out_of_range),
        ("a boolean coordinate", "position_required", "fail", star_update(ra_deg=True)),
        ("Gaia DR2", "position_catalog", "fail", star_update(position_catalog="Gaia DR2")),
        ("bare Gaia", "position_catalog", "fail", star_update(position_catalog="Gaia")),
        ("not in Gaia", "position_catalog", "fail", star_update(position_catalog="UCAC4 (not in Gaia)")),
        ("a blank non-Gaia catalog", "position_catalog", "fail", star_update(in_gaia=False, position_catalog=" ")),
        ("a blank name", "name_required", "fail", star_update(name=" ")),
        ("a blank type", "type_required", "fail", star_update(variability_type="")),
        ("a missing magnitude", "mag_required", "fail", star_update(max_mag=None)),
        ("a reversed range", "mag_order", "fail", star_update(max_mag=15, min_mag=12)),
        ("a blank passband", "passband_required", "fail", star_update(passband="")),
        ("clear on the maximum", "passband_clear", "fail", star_update(passband="clear")),
        ("CR without an airmass check", "unfiltered_airmass", "fail", star_update(passband="CR")),
        ("an amplitude without its passband", "amplitude_passband", "fail", star_update(min_is_amplitude=True, min_mag=0.4)),
        ("CR amplitude without an airmass check", "unfiltered_airmass", "fail", star_update(min_is_amplitude=True, min_mag=0.4, amplitude_passband="CR")),
        ("a globular-cluster star", "object_class", "fail", star_update(object_class="globular-cluster")),
        ("a truthy historical flag", "object_class", "fail", star_update(object_class="globular-cluster", historical_exception=1)),
        ("surveys_used as a string", "surveys_used", "fail", star_update(surveys_used="TESS")),
        ("a missing survey list", "surveys_used", "fail", star_pop("surveys_used")),
        ("a known survey without an id", "survey_id", "fail", star_update(survey_ids={})),
        ("a known survey without its bibcode", "survey_bibcode", "fail", star_update(references=[])),
        ("a period that is not a number", "period_epoch", "fail", star_update(period_days="2.3")),
        ("a period without an epoch", "period_epoch", "fail", star_pop("epoch_jd")),
        ("an MJD-sized epoch", "epoch_jd", "warn", star_update(epoch_jd=60000.5)),
        ("a period without a phase plot", "period_phase", "fail", drop_role("phase")),
        ("no period and no JD plot", "jd_plot", "fail", chain(star_update(period_days=None), drop_jd_keep_phase)),
        ("a period without a JD plot", "jd_plot", "warn", drop_jd_keep_phase),
        ("a required finding chart", "finding_chart", "fail", star_update(finding_chart_required=True)),
        ("an empty plot filename", "plot_filename", "fail", add_plot({"role": "jd", "filename": "", "format": "png"})),
        ("a plot with no type", "plot_format", "fail", add_plot({"role": "jd", "filename": "curve"})),
        ("a gzipped FITS plot", "plot_forbidden", "fail", add_plot({"role": "jd", "filename": "curve.fits.gz"})),
        ("an unusual plot type", "plot_unusual", "warn", add_plot({"role": "jd", "filename": "curve.webp", "format": "webp"})),
        ("an essay phrase", "remark_phrase", "fail", star_update(remarks="Please delve into the dip.")),
        ("a URL in remarks", "remark_reference", "fail", star_update(remarks="See https://example.com/note")),
        ("a bibcode in remarks", "remark_reference", "fail", star_update(remarks="Reduced as in 2019PASP..131a8003M.")),
        ("a dash used as a break", "remark_dash", "warn", star_update(remarks="analysis \u2014 the curve")),
        ("a long remark", "remark_length", "warn", star_update(remarks=" ".join(["alpha"] * 81))),
        ("a missing witness", "witness_required", "fail", packet_pop("witness_file")),
        ("a witness for a different file", "witness_literature", "fail", witness_update(literature_file="other.json")),
        ("a witness from the same pass", "witness_same_pass", "fail", witness_update(same_pass=True)),
        ("a witness plot that is not on the star", "witness_plot", "fail", witness_update(plot="nope.png")),
        ("a witness that skipped the bibcode", "witness_bibcode", "fail", witness_update(bibcodes_checked=[])),
        ("a missing literature file", "literature_required", "fail", packet_pop("literature_file")),
        ("literature for a different position", "literature_position", "fail", star_update(ra_deg=326.679)),
        ("a tiny search radius", "literature_radius", "fail", lit_update(radius_arcsec=0.5)),
        ("a search from 2020", "literature_age", "fail", lit_update(queried_at="2020-01-01T00:00:00+00:00")),
        ("an empty service list", "literature_incomplete", "fail", lit_update(services=[])),
        ("a failed service on a revision", "literature_down", "warn", service_down("SIMBAD")),
        ("five open drafts", "draft_cap", "fail", packet_update(open_drafts=5)),
        ("a negative draft count", "draft_cap", "fail", packet_update(open_drafts=-1)),
        ("a fractional draft age", "draft_age", "fail", packet_update(oldest_open_draft_days=1.5)),
        ("a boolean draft age", "draft_age", "fail", packet_update(oldest_open_draft_days=True)),
        ("an old open draft", "draft_age", "warn", packet_update(oldest_open_draft_days=53)),
        ("agent mail", "staff_mail", "fail", packet_update(agent_sent_mail=True)),
    )
    for label, rule_id, severity, edit in singles:
        expect_only(label, check_ready(edit), rule_id, severity)

    surveys_string = check_ready(star_update(surveys_used="TESS"))
    expect_absent("a survey string is not read letter by letter", surveys_string, "survey_unknown")
    references_number = check_ready(star_update(references=5))
    expect_has("a numeric references field fails", references_number, "references")
    expect_has("a missing discovery flag fails closed", check_ready(star_pop("discovery_claim")), "discovery_claim")
    expect_has("a non-boolean discovery flag fails closed", check_ready(star_update(discovery_claim="yes")), "discovery_claim")

    css = check_ready(css_survey)
    expect_has("CSS is not a CRTS alias", css, "survey_unknown", "fail")
    css_text = " ".join(item.message for item in css if item.rule_id == "survey_unknown")
    expect("CSS warning names the missing alias", "not aliased to CRTS" in css_text, css_text)

    unknown = check_ready(two_unknown)
    unknown_fail = [item for item in unknown if item.rule_id == "survey_unknown" and item.severity == "fail"]
    unknown_warn = [item for item in unknown if item.rule_id == "survey_unknown" and item.severity == "warn"]
    expect("one spare bibcode warns for one unknown survey", len(unknown_warn) == 1, finding_text(unknown))
    expect("the second unknown survey still fails", len(unknown_fail) == 1, finding_text(unknown))
    expect_has("two unknown surveys cover survey_unknown", unknown, "survey_unknown", "fail")

    closed = check_ready(star_pop("discovery_claim"))
    expect_has("a missing discovery flag also checks hits", closed, "prior_hits")

    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        packet = stage_example(base, "good.json")
        star = packet["stars"][0]
        star["surveys_used"] = ["ATLAS online data"]
        star["references"] = [{"bibcode": "2018PASP..130f4505T"}]
        star["survey_ids"] = {"ATLAS": "ATLAS-FIXTURE"}
        witness = json.loads((base / "good-witness.json").read_text(encoding="utf-8"))
        witness["bibcodes_checked"] = ["2018PASP..130f4505T"]
        (base / "good-witness.json").write_text(json.dumps(witness), encoding="utf-8")
        expect_empty("ATLAS alias passes", check_submission.check_packet(packet, base))

    expect("VSX parser", search_literature.parse_vsx_xml(VSX_SAMPLE) == ["SS Cyg"])
    expect("VSX empty cone", search_literature.parse_vsx_xml(VSX_EMPTY) == [])
    expect("VSX keeps an empty name", search_literature.parse_vsx_xml(VSX_BLANK_NAME) == [""])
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
    expect("SIMBAD keeps the type", search_literature.parse_simbad_rows(SIMBAD_SAMPLE) == [("V* SS Cyg", "CataclyV*")])
    expect("SIMBAD zero hits", search_literature.parse_simbad(SIMBAD_ZERO) == [])
    expect("SIMBAD keeps an empty name", search_literature.parse_simbad_rows(SIMBAD_BLANK) == [("", "Galaxy")])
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

        search_literature.fetch = lambda url: (200, "<html>no</html>")
        not_xml = search_literature.query_vsx(10, 10, 5)
        expect("non-XML VSX says the body is not XML", not_xml["status"] == "down" and not_xml["note"] == "body is not XML", not_xml["note"])

        search_literature.fetch = lambda url: (503, "no")
        http_down = search_literature.query_vsx(10, 10, 5)
        expect("non-200 VSX notes the code", http_down["status"] == "down" and http_down["note"] == "HTTP 503", http_down["note"])

        search_literature.fetch = lambda url: (200, VSX_EMPTY)
        vsx_zero = search_literature.query_vsx(10, 10, 5)
        expect("empty VSX cone is zero", vsx_zero["status"] == "ok" and vsx_zero["hits"] == 0, vsx_zero["note"])

        search_literature.fetch = lambda url: (200, VSX_BLANK_NAME)
        vsx_blank = search_literature.query_vsx(10, 10, 5)
        expect("empty VSX name still counts", vsx_blank["status"] == "ok" and vsx_blank["hits"] == 1 and vsx_blank["names"] == [""], str(vsx_blank))

        search_literature.fetch = lambda url: (200, "<html><body>no</body></html>")
        simbad_down = search_literature.query_simbad(10, 10, 5)
        expect("SIMBAD html is down", simbad_down["status"] == "down", simbad_down["note"])

        search_literature.fetch = lambda url: (200, SIMBAD_SAMPLE)
        simbad_hit = search_literature.query_simbad(10, 10, 5)
        expect(
            "SIMBAD query keeps the type",
            simbad_hit["status"] == "ok" and simbad_hit["names"] == ["V* SS Cyg"] and simbad_hit["types"] == ["CataclyV*"],
            str(simbad_hit),
        )

        search_literature.fetch = lambda url: (200, SIMBAD_BLANK)
        simbad_blank = search_literature.query_simbad(10, 10, 5)
        expect("empty SIMBAD name still counts", simbad_blank["hits"] == 1 and simbad_blank["types"] == ["Galaxy"], str(simbad_blank))

        search_literature.fetch = lambda url: (200, VIZIER_ZERO)
        vizier_zero = search_literature.query_vizier("VizieR VSX", "B/vsx/vsx", "Name", 10, 10, 5)
        expect("empty VizieR table is zero", vizier_zero["status"] == "ok" and vizier_zero["hits"] == 0, vizier_zero["note"])

        search_literature.fetch = lambda url: (200, ATLAS_HIT)
        atlas_hit = search_literature.query_vizier(
            "VizieR ATLAS variables",
            "J/AJ/156/241/table4",
            "ATOID",
            275.576710,
            -14.605670,
            2,
            type_column="Class",
        )
        expect(
            "ATLAS query keeps the class",
            atlas_hit["status"] == "ok" and atlas_hit["names"] == ["J275.5767-14.6056"] and atlas_hit["types"] == ["dubious"],
            str(atlas_hit),
        )

        def fake_fetch(url: str) -> tuple[int, str]:
            text = urllib.parse.unquote(url)
            if "simbad" in text:
                return 200, SIMBAD_ZERO
            if "asu-tsv" in text and "J/AJ/156/241/table4" in text:
                return 200, vizier_header("J/AJ/156/241/table4", "ATOID", "Class")
            if "asu-tsv" in text and "I/358/varisum" in text:
                return 200, vizier_header("I/358/varisum", "Source")
            if "asu-tsv" in text and "B/gcvs/gcvs_cat" in text:
                return 200, vizier_header("B/gcvs/gcvs_cat", "GCVS")
            if "asu-tsv" in text and "B/vsx/vsx" in text:
                return 200, vizier_header("B/vsx/vsx", "Name")
            if "vsx.aavso.org" in text:
                return 200, VSX_EMPTY
            return 0, text

        search_literature.fetch = fake_fetch
        payload = search_literature.search(10, 10, 5)
        names = [item["name"] for item in payload["services"]]
        expect(
            "search queries every literature service",
            names == [item["name"] for item in obligations["literature_services"]],
            str(names),
        )
        expect(
            "offline search parses every service",
            all(item["status"] == "ok" and item["hits"] == 0 and "types" in item for item in payload["services"]),
            str(payload["services"]),
        )

        def timed_out(request, timeout=40):
            raise TimeoutError("timed out")

        search_literature.fetch = original_fetch
        urllib.request.urlopen = timed_out
        code, body = search_literature.fetch("https://vsx.aavso.org/")
        expect("fetch timeout is a failed query", code == 0 and "timed out" in body, body)
    finally:
        search_literature.fetch = original_fetch
        urllib.request.urlopen = original_urlopen

    source = Path(check_submission.__file__).read_text(encoding="utf-8")
    emitted = set(re.findall(r'add\(\s*findings,\s*"([a-z0-9_]+)"', source))
    expect(
        "every rule id is tested",
        COVERED == emitted,
        f"missing {sorted(emitted - COVERED)} extra {sorted(COVERED - emitted)}",
    )
    print("self_test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
