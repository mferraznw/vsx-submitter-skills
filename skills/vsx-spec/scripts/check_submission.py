#!/usr/bin/env python3
"""Check a VSX draft against skills/vsx-spec/references/obligations.json.

Exit 0 when nothing fails. Exit 1 when a rule fails. Warnings do not fail.
The script does not submit, email, or post.
"""

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBLIGATIONS_PATH = ROOT / "references" / "obligations.json"
BIBCODE = re.compile(r"^\d{4}[0-9A-Za-z&.]{15}$")
BIBCODE_TEXT = re.compile(r"(?<![0-9A-Za-z&.])\d{4}[0-9A-Za-z&.]{15}(?![0-9A-Za-z&])")
URL_IN_REMARK = re.compile(r"https?://|\bwww\.", re.IGNORECASE)
BREAK_DASH = re.compile(r"\s(?:\u2014|\u2013|--)\s")
CLEAR_PASSBANDS = {"clear", "unfiltered"}
GLOBULAR = {"globular", "globular-cluster", "extragalactic"}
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


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def add(findings: list[Finding], rule_id: str, source: str, message: str, severity: str = "fail") -> None:
    findings.append(Finding(rule_id, severity, source, message))


def survey_table(obligations: dict) -> dict[str, dict]:
    table: dict[str, dict] = {}
    for row in obligations["surveys"]:
        table[row["key"].casefold()] = row
        for alias in row.get("aliases") or []:
            table[str(alias).casefold()] = row
    return table


def file_name(star: dict, packet: dict, key: str) -> str | None:
    """Star value wins. None means absent. Empty string means present but unusable."""
    for source in (star, packet):
        if key not in source or source.get(key) is None:
            continue
        value = source.get(key)
        if not isinstance(value, str) or not value.strip():
            return ""
        return value
    return None


def related(base: Path, name: str | None) -> tuple[dict | None, str]:
    """Return (object, problem). problem is ok, missing, invalid, or unreadable."""
    if name is None:
        return None, "missing"
    if not isinstance(name, str) or not name.strip():
        return None, "invalid"
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        return None, "invalid"
    full = (base / path).resolve()
    try:
        full.relative_to(base.resolve())
    except ValueError:
        return None, "invalid"
    if not full.is_file():
        return None, "missing"
    try:
        return load_json(full), "ok"
    except (OSError, ValueError, json.JSONDecodeError):
        return None, "unreadable"


def plot_types(plot: dict) -> set[str]:
    filename = str(plot.get("filename") or "")
    found = {part.lower().lstrip(".") for part in Path(filename).suffixes}
    declared = str(plot.get("format") or "").lower().lstrip(".")
    if declared:
        found.add(declared)
    return {item for item in found if item}


def parsed_time(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def separation_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    """Sky separation in degrees. RA wraps at 0/360 and is scaled by cos(dec)."""
    dra = (ra2 - ra1 + 180.0) % 360.0 - 180.0
    ddec = dec2 - dec1
    scale = math.cos(math.radians((dec1 + dec2) / 2.0))
    return math.hypot(dra * scale, ddec)


def dash_break(text: str) -> bool:
    for match in BREAK_DASH.finditer(text):
        before = text[: match.start()].rstrip()
        after = text[match.end() :].lstrip()
        if before and after and before[-1].isdigit() and after[0].isdigit():
            continue
        return True
    return False


def service_names(obligations: dict) -> list[str]:
    return [str(item["name"]) for item in obligations["literature_services"]]


def check_literature(
    star: dict,
    label: str,
    literature: dict | None,
    problem: str,
    witness: dict | None,
    obligations: dict,
    findings: list[Finding],
    discovery: bool,
) -> None:
    if literature is None:
        if problem == "unreadable":
            message = f"{label} literature file could not be read."
        elif problem == "invalid":
            message = f"{label} literature_file must be a relative file name."
        elif problem == "missing" and file_name(star, {}, "literature_file") is not None:
            message = f"{label} literature file is missing."
        else:
            message = f"{label} needs a literature_file from search_literature.py."
        add(findings, "literature_required", "aavso", message)
        return

    ra, dec = star.get("ra_deg"), star.get("dec_deg")
    lit_ra, lit_dec = literature.get("ra_deg"), literature.get("dec_deg")
    tolerance = float(obligations["pack"]["coordinate_match_deg"])
    if is_number(ra) and is_number(dec) and (
        not is_number(lit_ra)
        or not is_number(lit_dec)
        or separation_deg(float(ra), float(dec), float(lit_ra), float(lit_dec)) > tolerance
    ):
        add(
            findings,
            "literature_position",
            "aavso",
            f"{label} literature file is for a different position than this star.",
        )

    minimum = float(obligations["pack"]["min_radius_arcsec"])
    radius = literature.get("radius_arcsec")
    if not is_number(radius) or float(radius) < minimum:
        shown = radius if is_number(radius) else "missing"
        add(
            findings,
            "literature_radius",
            "pack",
            f"{label} literature radius is {shown} arcsec. The pack minimum is {minimum:g}. Guidelines III.c asks for an area search.",
        )

    max_age = float(obligations["pack"]["literature_max_age_days"])
    stamp = parsed_time(literature.get("queried_at"))
    if stamp is None or (utcnow() - stamp).total_seconds() > max_age * 86400:
        add(
            findings,
            "literature_age",
            "pack",
            f"{label} literature search is older than {max_age:g} days, or queried_at is missing.",
        )

    services = literature.get("services")
    required = service_names(obligations)
    if not isinstance(services, list) or any(not isinstance(item, dict) for item in services):
        add(findings, "literature_incomplete", "aavso", f"{label} literature services must be a list of service objects.")
        return
    present = {str(item.get("name") or "") for item in services}
    missing = [name for name in required if name not in present]
    if missing:
        add(
            findings,
            "literature_incomplete",
            "aavso",
            f"{label} literature file is missing {', '.join(missing)}.",
        )
        return

    down: list[str] = []
    hits = 0
    for item in services:
        name = str(item.get("name") or "service")
        count = item.get("hits")
        if item.get("status") != "ok" or not is_int(count) or count < 0:
            down.append(name)
            continue
        hits += count
    if down and discovery:
        add(
            findings,
            "literature_down",
            "aavso",
            f"{label} discovery claim is blocked because these searches failed: {', '.join(down)}.",
        )
    elif down:
        add(
            findings,
            "literature_down",
            "aavso",
            f"{label} literature search had a failed service: {', '.join(down)}.",
            severity="warn",
        )
    note_min = int(obligations["pack"]["witness_note_min_chars"])
    note = str((witness or {}).get("note") or "").strip()
    if discovery and hits and not (
        witness
        and witness.get("prior_hits_reviewed") is True
        and witness.get("clearance") == "not_previously_published"
        and len(note) >= note_min
    ):
        add(
            findings,
            "prior_hits",
            "aavso",
            f"{label} claims a discovery while the literature file has {hits} hits. The witness has to review them and say why no hit is a prior report of this star's variability.",
        )


def check_star(
    star: dict,
    index: int,
    packet: dict,
    obligations: dict,
    findings: list[Finding],
    base: Path,
) -> None:
    label = f"stars[{index}]"
    surveys = survey_table(obligations)
    allowed = {str(item) for item in obligations["plot_formats_allowed"]}
    forbidden = {str(item) for item in obligations["plot_formats_forbidden"]}
    unfiltered = {str(item) for item in obligations["unfiltered_passbands"]}
    warn_words = int(obligations["pack"]["remark_warn_words"])
    gaia_pattern = re.compile(str(obligations["gaia_release_pattern"]))

    claimed = star.get("discovery_claim", None)
    if not isinstance(claimed, bool):
        add(findings, "discovery_claim", "aavso", f"{label} discovery_claim must be true or false.")
        discovery = True
    else:
        discovery = claimed

    if not str(star.get("name") or "").strip():
        add(findings, "name_required", "aavso", f"{label} needs a catalog name.")

    ra, dec = star.get("ra_deg"), star.get("dec_deg")
    if not is_number(ra) or not is_number(dec):
        add(findings, "position_required", "aavso", f"{label} needs numeric ra_deg and dec_deg.")
    elif not (0 <= float(ra) < 360) or not (-90 <= float(dec) <= 90):
        add(findings, "position_range", "aavso", f"{label} coordinates are outside J2000 ranges.")

    catalog = str(star.get("position_catalog") or "")
    in_gaia = star.get("in_gaia", True)
    if in_gaia is not False and gaia_pattern.search(catalog) is None:
        add(
            findings,
            "position_catalog",
            "aavso",
            f"{label} position_catalog must match gaia_release_pattern, or set in_gaia false and name the other catalog.",
        )
    elif in_gaia is False and not catalog.strip():
        add(findings, "position_catalog", "aavso", f"{label} needs the catalog that supplied the position.")

    if not str(star.get("variability_type") or "").strip():
        add(findings, "type_required", "aavso", f"{label} needs a variability type.")

    max_mag, min_mag = star.get("max_mag"), star.get("min_mag")
    amplitude = star.get("min_is_amplitude") is True
    if not is_number(max_mag) or not is_number(min_mag):
        add(findings, "mag_required", "aavso", f"{label} needs numeric max_mag and min_mag.")
    elif amplitude and float(min_mag) <= 0:
        add(findings, "mag_order", "aavso", f"{label} min_mag is an amplitude and must be greater than 0.")
    elif not amplitude and float(max_mag) >= float(min_mag):
        add(
            findings,
            "mag_order",
            "aavso",
            f"{label} max_mag must be the brighter, smaller number, and the range must be nonzero.",
        )

    passband = str(star.get("passband") or "").strip()
    if not passband:
        add(findings, "passband_required", "aavso", f"{label} needs a passband.")
    elif passband in CLEAR_PASSBANDS:
        add(
            findings,
            "passband_clear",
            "aavso",
            f"{label} passband {passband!r} is not a passband for the maximum magnitude. Put an unfiltered amplitude in amplitude_passband.",
        )
    elif not amplitude and passband in unfiltered and star.get("airmass_checked") is not True:
        add(
            findings,
            "unfiltered_airmass",
            "aavso",
            f"{label} uses an unfiltered passband and needs airmass_checked true only after an airmass plot was inspected.",
        )
    if amplitude:
        amp_band = str(star.get("amplitude_passband") or "").strip()
        if not amp_band:
            add(
                findings,
                "amplitude_passband",
                "aavso",
                f"{label} min_is_amplitude is true and needs amplitude_passband for that amplitude.",
            )
        elif amp_band in unfiltered and star.get("airmass_checked") is not True:
            add(
                findings,
                "unfiltered_airmass",
                "aavso",
                f"{label} amplitude_passband {amp_band} is unfiltered and needs airmass_checked true only after an airmass plot was inspected.",
            )

    kind = str(star.get("object_class") or "").strip().casefold()
    exception = star.get("campaign_exception") is True or star.get("historical_exception") is True
    if not (kind == "galactic" or (kind in GLOBULAR and exception)):
        add(
            findings,
            "object_class",
            "aavso",
            f"{label} object_class must be galactic. A globular-cluster or extragalactic star is normally out of scope unless campaign_exception or historical_exception is true. Open-cluster members are galactic.",
        )

    if "surveys_used" not in star or not isinstance(star.get("surveys_used"), list):
        add(findings, "surveys_used", "aavso", f"{label} surveys_used must be a list. Use an empty list when no survey was used.")
        used: list = []
    else:
        used = star["surveys_used"]

    raw_refs = star.get("references", [])
    if raw_refs is None:
        raw_refs = []
    if not isinstance(raw_refs, list):
        add(findings, "references", "aavso", f"{label} references must be a list of objects with a bibcode.")
        raw_refs = []
    bibcodes = [str(ref.get("bibcode") or "") for ref in raw_refs if isinstance(ref, dict)]
    survey_ids = star.get("survey_ids") if isinstance(star.get("survey_ids"), dict) else {}
    known_bibcodes = {row["bibcode"] for row in obligations["surveys"]}
    no_alias = {str(item).casefold() for item in obligations.get("do_not_alias") or []}
    spare = [code for code in bibcodes if BIBCODE.fullmatch(code) and code not in known_bibcodes]
    for raw_key in used:
        key = str(raw_key)
        row = surveys.get(key.casefold())
        ident = str(survey_ids.get(key) or (survey_ids.get(row["key"]) if row else "") or "").strip()
        if row is None:
            alias_note = ""
            if key.casefold() in no_alias:
                alias_note = " CSS, MLS, and SSS are not aliased to CRTS."
            if spare:
                spare.pop(0)
                add(
                    findings,
                    "survey_unknown",
                    "aavso",
                    f"{label} survey {key} is not in the FAQ table. The extra bibcode is present and still needs a human check.{alias_note}",
                    severity="warn",
                )
            else:
                add(
                    findings,
                    "survey_unknown",
                    "aavso",
                    f"{label} survey {key} is not in the FAQ table. Add that survey paper's own bibcode. Do not reuse a bibcode from the FAQ table.{alias_note}",
                )
            if not ident:
                add(findings, "survey_id", "aavso", f"{label} needs survey_ids[{key}] set to that survey's identifier.")
            continue
        if row["bibcode"] not in bibcodes:
            add(
                findings,
                "survey_bibcode",
                "aavso",
                f"{label} uses {row['key']} and needs reference bibcode {row['bibcode']}.",
            )
        if not ident:
            add(
                findings,
                "survey_id",
                "aavso",
                f"{label} needs survey_ids[{row['key']}] set to that survey's identifier.",
            )

    period = star.get("period_days", None)
    plots = star.get("plots") if isinstance(star.get("plots"), list) else []
    roles = {str(plot.get("role") or "") for plot in plots if isinstance(plot, dict)}
    if period is not None and not is_number(period):
        add(findings, "period_epoch", "aavso", f"{label} period_days must be a number or null.")
    elif is_number(period) and (float(period) <= 0 or not is_number(star.get("epoch_jd"))):
        add(findings, "period_epoch", "aavso", f"{label} has a period and needs a positive period_days and an epoch_jd.")
    epoch = star.get("epoch_jd")
    epoch_floor = float(obligations["pack"]["epoch_jd_warn_below"])
    if is_number(epoch) and float(epoch) < epoch_floor:
        add(
            findings,
            "epoch_jd",
            "aavso",
            f"{label} epoch_jd {epoch} is below {epoch_floor:g}. Guidelines V.d expects an HJD, and an MJD-style survey date is too small.",
            severity="warn",
        )
    has_period = is_number(period) and float(period) > 0
    if has_period and "phase" not in roles:
        add(findings, "period_phase", "aavso", f"{label} has a period and needs a phase plot.")
    if not has_period and "jd" not in roles:
        add(findings, "jd_plot", "aavso", f"{label} has no period, so it needs a JD plot (role jd).")
    elif has_period and "jd" not in roles:
        add(
            findings,
            "jd_plot",
            "pack",
            f"{label} has a period. The FAQ asks for a phase plot. A JD plot is optional here.",
            severity="warn",
        )
    if star.get("finding_chart_required") is True and "finding" not in roles:
        add(findings, "finding_chart", "aavso", f"{label} needs a finding chart.")

    allowed_text = ", ".join(str(item) for item in obligations["plot_formats_allowed"])
    for plot in plots:
        if not isinstance(plot, dict):
            continue
        filename = str(plot.get("filename") or "").strip()
        if not filename:
            add(findings, "plot_filename", "pack", f"{label} every plot needs a non-empty filename.")
            continue
        exts = plot_types(plot)
        if not exts:
            add(findings, "plot_format", "aavso", f"{label} plot {filename} needs a filename extension or a format.")
        elif exts & forbidden:
            add(
                findings,
                "plot_forbidden",
                "aavso",
                f"{label} plot {filename} uses a forbidden type ({', '.join(sorted(exts & forbidden))}).",
            )
        elif not exts <= allowed:
            add(
                findings,
                "plot_unusual",
                "aavso",
                f"{label} plot {filename} is outside {allowed_text}.",
                severity="warn",
            )

    remarks = str(star.get("remarks") or "")
    folded = remarks.casefold()
    for phrase in REMARK_PHRASES:
        if phrase in folded:
            add(
                findings,
                "remark_phrase",
                "pack",
                f"{label} remarks contain {phrase!r}. Write only information about the star or the photometry that the form fields cannot hold.",
            )
    if URL_IN_REMARK.search(remarks) or BIBCODE_TEXT.search(remarks):
        add(
            findings,
            "remark_reference",
            "aavso",
            f"{label} remarks include a URL or a bibcode. The FAQ says those belong in the reference fields.",
        )
    if dash_break(remarks):
        add(
            findings,
            "remark_dash",
            "pack",
            f"{label} remarks use a dash as a break. Use a comma, period, or colon. A dash between two numbers is a range.",
            severity="warn",
        )
    words = remarks.split()
    if len(words) > warn_words:
        add(
            findings,
            "remark_length",
            "pack",
            f"{label} remarks are {len(words)} words. The pack warns above {warn_words}. AAVSO did not publish a word cap.",
            severity="warn",
        )

    lit_name = file_name(star, packet, "literature_file")
    wit_name = file_name(star, packet, "witness_file")
    literature, lit_problem = related(base, lit_name)
    witness, wit_problem = related(base, wit_name)
    check_literature(star, label, literature, lit_problem, witness, obligations, findings, discovery)

    if witness is None:
        if wit_problem == "unreadable":
            message = f"{label} witness file could not be read."
        elif wit_problem == "invalid":
            message = f"{label} witness_file must be a relative file name."
        elif wit_problem == "missing" and wit_name is not None:
            message = f"{label} witness file is missing."
        else:
            message = f"{label} needs a witness_file from a second pass."
        add(findings, "witness_required", "pack", message)
        return
    if isinstance(lit_name, str) and lit_name and witness.get("literature_file") != lit_name:
        add(findings, "witness_literature", "pack", f"{label} witness.literature_file must name the same literature file as this star.")
    if witness.get("same_pass") is not False:
        add(findings, "witness_same_pass", "pack", f"{label} witness.same_pass must be false. The authoring pass cannot witness itself.")
    names = {
        str(plot.get("filename") or "").strip()
        for plot in plots
        if isinstance(plot, dict) and str(plot.get("filename") or "").strip()
    }
    plot_name = str(witness.get("plot") or "").strip()
    if not plot_name or plot_name not in names:
        add(findings, "witness_plot", "pack", f"{label} witness.plot must name one of the plot files.")
    raw_checked = witness.get("bibcodes_checked")
    if not isinstance(raw_checked, list):
        add(findings, "witness_bibcode", "pack", f"{label} witness.bibcodes_checked must be a list.")
        raw_checked = []
    checked = {str(item) for item in raw_checked}
    for raw_key in used:
        row = surveys.get(str(raw_key).casefold())
        if row and row["bibcode"] not in checked:
            add(findings, "witness_bibcode", "pack", f"{label} witness did not check bibcode {row['bibcode']}.")


def same_star(left: dict, right: dict, tolerance: float) -> bool:
    left_name = str(left.get("name") or "").strip().casefold()
    right_name = str(right.get("name") or "").strip().casefold()
    if left_name and left_name == right_name:
        return True
    keys = ("ra_deg", "dec_deg")
    if all(is_number(left.get(key)) and is_number(right.get(key)) for key in keys):
        return (
            separation_deg(
                float(left["ra_deg"]),
                float(left["dec_deg"]),
                float(right["ra_deg"]),
                float(right["dec_deg"]),
            )
            <= tolerance
        )
    return False


def check_packet(packet: dict, base: Path) -> list[Finding]:
    obligations = load_obligations()
    findings: list[Finding] = []
    limits = obligations["limits"]
    status = str(packet.get("submitter_status") or "")
    stars = packet.get("stars")
    if not isinstance(stars, list) or not stars:
        add(findings, "one_star_until_approved", "aavso", "The packet needs a stars array with one object.")
        stars = []
    week = packet.get("submitted_this_week")
    if not is_int(week) or week < 0:
        add(findings, "weekly_cap", "aavso", "submitted_this_week must be an integer of 0 or more.")
        week_n = None
    else:
        week_n = week
    if status == "new":
        limit = int(limits["new_user_stars"])
        unapproved = packet.get("unapproved_submissions")
        if not is_int(unapproved) or unapproved < 0 or len(stars) != limit or unapproved != 0:
            add(
                findings,
                "one_star_until_approved",
                "aavso",
                f"A new submitter prepares {limit} star. unapproved_submissions must be 0 until that star is approved.",
            )
    elif status == "returning":
        pass
    else:
        add(findings, "one_star_until_approved", "aavso", "submitter_status must be new or returning.")
    if status in {"new", "returning"} and week_n is not None:
        cap = int(limits["weekly_cap"])
        if week_n + len(stars) > cap:
            add(findings, "weekly_cap", "aavso", f"This week already has {week_n} submissions. The cap is {cap}, including this packet.")

    drafts = packet.get("open_drafts")
    draft_cap = int(limits["max_open_drafts"])
    if not is_int(drafts) or drafts < 0 or drafts >= draft_cap:
        add(findings, "draft_cap", "aavso", f"open_drafts must be an integer under {draft_cap}. It counts drafts already saved at VSX and does not include this packet.")
    age = packet.get("oldest_open_draft_days", None)
    draft_days = int(limits["draft_days"])
    if age is not None:
        if not is_int(age) or age < 0:
            add(findings, "draft_age", "aavso", "oldest_open_draft_days must be an integer of 0 or more, or be omitted.")
        elif age >= draft_days - 7:
            add(
                findings,
                "draft_age",
                "aavso",
                f"An open draft is {age} days old. VSX deletes stalled drafts at {draft_days} days.",
                severity="warn",
            )
    if packet.get("agent_sent_mail", False) is not False:
        add(
            findings,
            "staff_mail",
            "pack",
            "agent_sent_mail must be false. This pack does not send queue or status mail. The VSX forum and the VSX mailbox are the person's.",
        )

    tolerance = float(obligations["pack"]["coordinate_match_deg"])
    seen: list[tuple[int, dict]] = []
    for index, star in enumerate(stars):
        if not isinstance(star, dict):
            add(findings, "name_required", "aavso", f"stars[{index}] must be an object.")
            continue
        for previous_index, previous in seen:
            if same_star(previous, star, tolerance):
                add(
                    findings,
                    "duplicate_star",
                    "pack",
                    f"stars[{index}] repeats stars[{previous_index}]. One packet does not file the same star twice.",
                )
                break
        seen.append((index, star))
        check_star(star, index, packet, obligations, findings, base)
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
