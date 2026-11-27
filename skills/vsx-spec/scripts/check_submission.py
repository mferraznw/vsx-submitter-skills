#!/usr/bin/env python3
"""Check a VSX draft against skills/vsx-spec/references/obligations.json.

Exit 0 when nothing fails. Exit 1 when a rule fails. Warnings do not fail.
The script does not submit, email, or post.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBLIGATIONS_PATH = ROOT / "references" / "obligations.json"
UNFILTERED = {"clear", "unfiltered", "cv", "c"}
BIBCODE = __import__("re").compile(r"^\d{4}[0-9A-Za-z&.]+$")
REMARK_PHRASES = (
    "as an ai",
    "as a language model",
    "it is important to note",
    "it's important to note",
    "delve",
    "in conclusion",
    "comprehensive analysis",
    "i hope this",
    "our methodology",
    "this submission demonstrates",
)


@dataclass
class Finding:
    rule_id: str
    severity: str
    source: str
    message: str


def load_obligations() -> dict:
    return json.loads(OBLIGATIONS_PATH.read_text(encoding="utf-8"))


def load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must be a JSON object")
    return data


def related(base: Path, name: str | None) -> dict | None:
    if not name:
        return None
    path = (base / name).resolve()
    if not path.is_file():
        return None
    return load_json(path)


def add(findings: list[Finding], rule_id: str, source: str, message: str, severity: str = "fail") -> None:
    findings.append(Finding(rule_id, severity, source, message))


def survey_table(obligations: dict) -> dict[str, dict]:
    return {row["key"].casefold(): row for row in obligations["surveys"]}


def extension_of(plot: dict) -> str:
    filename = str(plot.get("filename") or "")
    suffix = Path(filename).suffix.lower().lstrip(".")
    declared = str(plot.get("format") or suffix).lower().lstrip(".")
    return declared or suffix


def check_star(
    star: dict,
    index: int,
    obligations: dict,
    findings: list[Finding],
    literature: dict | None,
    witness: dict | None,
) -> None:
    label = f"stars[{index}]"
    surveys = survey_table(obligations)
    allowed = set(obligations["plot_formats_allowed"])
    forbidden = set(obligations["plot_formats_forbidden"])
    warn_words = int(obligations["pack"]["remark_warn_words"])

    if not str(star.get("name") or "").strip():
        add(findings, "name_required", "aavso", f"{label} needs a catalog name.")

    ra, dec = star.get("ra_deg"), star.get("dec_deg")
    if not isinstance(ra, (int, float)) or not isinstance(dec, (int, float)):
        add(findings, "position_required", "aavso", f"{label} needs numeric ra_deg and dec_deg.")
    elif not (0 <= float(ra) < 360) or not (-90 <= float(dec) <= 90):
        add(findings, "position_range", "aavso", f"{label} coordinates are outside J2000 ranges.")

    catalog = str(star.get("position_catalog") or "")
    in_gaia = star.get("in_gaia", True)
    if in_gaia and "gaia" not in catalog.casefold():
        add(
            findings,
            "position_catalog",
            "aavso",
            f"{label} position_catalog must name the Gaia release used, or set in_gaia false and name the other catalog.",
        )
    elif not in_gaia and not catalog.strip():
        add(findings, "position_catalog", "aavso", f"{label} needs the catalog that supplied the position.")

    if not str(star.get("variability_type") or "").strip():
        add(findings, "type_required", "aavso", f"{label} needs a variability type.")

    max_mag, min_mag = star.get("max_mag"), star.get("min_mag")
    if not isinstance(max_mag, (int, float)) or not isinstance(min_mag, (int, float)):
        add(findings, "mag_required", "aavso", f"{label} needs numeric max_mag and min_mag.")
    elif float(max_mag) >= float(min_mag):
        add(
            findings,
            "mag_order",
            "aavso",
            f"{label} max_mag must be the brighter, smaller number, and the range must be nonzero.",
        )

    passband = str(star.get("passband") or "").strip()
    if not passband:
        add(findings, "passband_required", "aavso", f"{label} needs a passband.")
    elif passband.casefold() in UNFILTERED and not star.get("airmass_checked"):
        add(
            findings,
            "unfiltered_airmass",
            "aavso",
            f"{label} uses an unfiltered passband and needs airmass_checked true only after an airmass plot was inspected.",
        )

    object_class = str(star.get("object_class") or "").casefold()
    if object_class != "galactic" and not star.get("campaign_exception"):
        add(
            findings,
            "object_class",
            "aavso",
            f"{label} object_class must be galactic. Cluster and extragalactic stars are out of scope unless a campaign exception is set.",
        )

    used = star.get("surveys_used") or []
    if not isinstance(used, list):
        used = []
    references = star.get("references") or []
    bibcodes = {
        str(ref.get("bibcode") or "")
        for ref in references
        if isinstance(ref, dict)
    }
    survey_ids = star.get("survey_ids") or {}
    if not isinstance(survey_ids, dict):
        survey_ids = {}
    for raw_key in used:
        key = str(raw_key)
        row = surveys.get(key.casefold())
        if row is None:
            own = [code for code in bibcodes if BIBCODE.match(code)]
            if not own:
                add(
                    findings,
                    "survey_unknown",
                    "aavso",
                    f"{label} survey {key} is not in the FAQ table. Add that survey paper's real bibcode. Do not invent one.",
                )
            else:
                add(
                    findings,
                    "survey_unknown",
                    "aavso",
                    f"{label} survey {key} is not in the FAQ table. The bibcode is present and still needs a human check.",
                    severity="warn",
                )
            continue
        if row["bibcode"] not in bibcodes:
            add(
                findings,
                "survey_bibcode",
                "aavso",
                f"{label} uses {row['key']} and needs reference bibcode {row['bibcode']}.",
            )
        if not str(survey_ids.get(key) or survey_ids.get(row["key"]) or "").strip():
            add(
                findings,
                "survey_id",
                "aavso",
                f"{label} needs survey_ids[{row['key']}] set to that survey's identifier.",
            )

    period = star.get("period_days")
    plots = star.get("plots") or []
    if not isinstance(plots, list):
        plots = []
    roles = {str(plot.get("role") or "") for plot in plots if isinstance(plot, dict)}
    if isinstance(period, (int, float)):
        if float(period) <= 0 or not isinstance(star.get("epoch_jd"), (int, float)):
            add(findings, "period_epoch", "aavso", f"{label} has a period and needs a positive period_days and an epoch_jd.")
        if "phase" not in roles:
            add(findings, "period_phase", "aavso", f"{label} has a period and needs a phase plot.")
    if "jd" not in roles:
        add(findings, "jd_plot", "aavso", f"{label} needs a JD plot (role jd).")
    if star.get("finding_chart_required") and "finding" not in roles:
        add(findings, "finding_chart", "aavso", f"{label} needs a finding chart.")

    for plot in plots:
        if not isinstance(plot, dict):
            continue
        ext = extension_of(plot)
        filename_ext = Path(str(plot.get("filename") or "")).suffix.lower().lstrip(".")
        exts = {item for item in (ext, filename_ext) if item}
        if exts & forbidden:
            add(findings, "plot_forbidden", "aavso", f"{label} plot {plot.get('filename')} uses a forbidden type ({', '.join(sorted(exts & forbidden))}).")
        elif exts and not exts <= allowed:
            add(
                findings,
                "plot_unusual",
                "aavso",
                f"{label} plot {plot.get('filename')} is outside jpg, png, and gif.",
                severity="warn",
            )

    remarks = str(star.get("remarks") or "")
    folded = remarks.casefold()
    for phrase in REMARK_PHRASES:
        if phrase in folded:
            add(findings, "remark_phrase", "pack", f"{label} remarks contain {phrase!r}. A remark is a leftover fact, not an essay.")
    if "\u2014" in remarks or "\u2013" in remarks or " -- " in remarks:
        add(findings, "remark_dash", "pack", f"{label} remarks use a dash as a break. Use a comma, period, or colon.")
    words = remarks.split()
    if len(words) > warn_words:
        add(
            findings,
            "remark_length",
            "pack",
            f"{label} remarks are {len(words)} words. The pack warns above {warn_words}. AAVSO did not publish a word cap.",
            severity="warn",
        )

    discovery = bool(star.get("discovery_claim"))
    if literature is None:
        add(findings, "literature_required", "aavso", f"{label} needs a literature_file from search_literature.py.")
    else:
        services = literature.get("services") or []
        down = [item.get("name") for item in services if item.get("status") != "ok"]
        hits = sum(int(item.get("hits") or 0) for item in services if item.get("status") == "ok")
        if down and discovery:
            add(findings, "literature_down", "aavso", f"{label} discovery claim is blocked because these searches failed: {', '.join(map(str, down))}.")
        elif down:
            add(
                findings,
                "literature_down",
                "aavso",
                f"{label} literature search had a failed service: {', '.join(map(str, down))}.",
                severity="warn",
            )
        if discovery and hits and not (
            witness
            and witness.get("prior_hits_reviewed")
            and witness.get("clearance") == "not_previously_published"
            and len(str(witness.get("note") or "")) >= 40
        ):
            add(
                findings,
                "prior_hits",
                "aavso",
                f"{label} claims a discovery while the literature file has {hits} hits. The witness has to review them and say why they are not this star.",
            )

    if witness is None:
        add(findings, "witness_required", "pack", f"{label} needs a witness_file from a second pass.")
        return
    if witness.get("same_pass") is not False:
        add(findings, "witness_same_pass", "pack", f"{label} witness.same_pass must be false. The authoring pass cannot witness itself.")
    names = {str(plot.get("filename") or "") for plot in plots if isinstance(plot, dict)}
    if str(witness.get("plot") or "") not in names:
        add(findings, "witness_plot", "pack", f"{label} witness.plot must name one of the plot files.")
    checked = set(witness.get("bibcodes_checked") or [])
    for raw_key in used:
        row = surveys.get(str(raw_key).casefold())
        if row and row["bibcode"] not in checked:
            add(findings, "witness_bibcode", "pack", f"{label} witness did not check bibcode {row['bibcode']}.")


def check_packet(packet: dict, base: Path) -> list[Finding]:
    obligations = load_obligations()
    findings: list[Finding] = []
    status = str(packet.get("submitter_status") or "")
    stars = packet.get("stars")
    if not isinstance(stars, list) or not stars:
        add(findings, "one_star_until_approved", "aavso", "The packet needs a stars array with one object.")
        stars = []
    week = packet.get("submitted_this_week")
    week_n = week if isinstance(week, int) else 99
    if status == "new":
        if len(stars) != 1 or week_n != 0:
            add(
                findings,
                "one_star_until_approved",
                "aavso",
                "A new submitter prepares one star, and submitted_this_week stays 0 until that star is approved.",
            )
    elif status == "returning":
        cap = int(obligations["limits"]["weekly_cap"])
        if week_n + len(stars) > cap:
            add(findings, "weekly_cap", "aavso", f"This week already has {week_n} submissions. The cap is {cap}, including this packet.")
    else:
        add(findings, "one_star_until_approved", "aavso", "submitter_status must be new or returning.")

    drafts = packet.get("open_drafts")
    if not isinstance(drafts, int) or drafts >= int(obligations["limits"]["max_open_drafts"]):
        add(findings, "draft_cap", "aavso", "open_drafts must be an integer under 5.")
    age = packet.get("oldest_open_draft_days")
    if isinstance(age, int) and age >= int(obligations["limits"]["draft_days"]) - 7:
        add(
            findings,
            "draft_age",
            "aavso",
            f"An open draft is {age} days old. VSX deletes stalled drafts at 60 days.",
            severity="warn",
        )
    if packet.get("contacted_staff"):
        add(findings, "staff_mail", "pack", "Do not email AAVSO staff or post a queue-status note from this pack.")

    literature = related(base, packet.get("literature_file"))
    witness = related(base, packet.get("witness_file"))
    if packet.get("literature_file") and literature is None:
        add(findings, "literature_required", "aavso", "literature_file is set but the file is missing.")
    if packet.get("witness_file") and witness is None:
        add(findings, "witness_required", "pack", "witness_file is set but the file is missing.")
    if witness and packet.get("literature_file") and witness.get("literature_file") != packet.get("literature_file"):
        add(findings, "witness_literature", "pack", "witness.literature_file must name the same literature file as the packet.")

    for index, star in enumerate(stars):
        if not isinstance(star, dict):
            add(findings, "name_required", "aavso", f"stars[{index}] must be an object.")
            continue
        check_star(star, index, obligations, findings, literature, witness)
    return findings


def check(path: Path) -> list[Finding]:
    packet = load_json(path)
    return check_packet(packet, path.parent)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_submission.py submission.json", file=sys.stderr)
        return 1
    path = Path(argv[1])
    try:
        findings = check(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"packet\tfail\tpack\t{exc}")
        return 1
    for item in findings:
        print(f"{item.rule_id}\t{item.severity}\t{item.source}\t{item.message}")
    return 1 if any(item.severity == "fail" for item in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
