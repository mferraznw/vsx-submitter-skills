#!/usr/bin/env python3
"""Write a literature file for one J2000 position.

VSX radius is degrees. SIMBAD and VizieR radii are arcseconds.
A failed service is status "down". Zero hits are recorded only when the body parsed.
Service names match required_services in references/obligations.json.
Exit 0 when every service is ok. Exit 2 when any service is down.
"""

from __future__ import annotations

import argparse
import http.client
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

UA = "vsx-submitter-skills/0.1 (github.com/mferraznw/vsx-submitter-skills)"
VSX_URL = "https://vsx.aavso.org/index.php"
SIMBAD_URL = "https://simbad.cfa.harvard.edu/simbad/sim-script"
VIZIER_URL = "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv"
SIMBAD_EMPTY = "no astronomical object found"


def fetch(url: str) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read()
        except (OSError, http.client.HTTPException):
            raw = b""
        return exc.code, raw.decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        reason = getattr(exc, "reason", exc)
        return 0, str(reason)


def service(name: str, status: str, hits: int, names: list[str], url: str, note: str = "") -> dict:
    return {
        "name": name,
        "status": status,
        "hits": hits,
        "names": names[:20],
        "url": url,
        "note": note,
    }


def parse_vsx_xml(body: str) -> list[str]:
    root = ET.fromstring(body)
    if root.tag != "VSXObjects":
        raise ValueError(f"unexpected root {root.tag}")
    return [item.findtext("Name") or "" for item in root.findall("VSXObject")]


def parse_vizier_tsv(body: str, expected_source: str | None = None, expected_column: str | None = None) -> list[str]:
    if "Error=" in body:
        raise ValueError("VizieR reported an error")
    if "#Table" not in body:
        raise ValueError("VizieR body has no table")
    if expected_source and f"#Name: {expected_source}" not in body:
        raise ValueError(f"VizieR body is not {expected_source}")
    if expected_column and f"#Column\t{expected_column}\t" not in body:
        raise ValueError(f"VizieR body has no {expected_column} column")
    lines = body.splitlines()
    start = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped and set(stripped) <= set("- \t") and "-" in stripped:
            start = index + 1
            break
    if start is None:
        trailing = [line for line in lines if line.strip() and not line.startswith("#")]
        if trailing:
            raise ValueError("VizieR table had no data separator")
        return []
    names = []
    for line in lines[start:]:
        if not line.strip() or line.startswith("#"):
            continue
        names.append(line.split("\t", 1)[0].strip())
    return names


def parse_simbad(body: str) -> list[str]:
    folded = body.casefold()
    if "incorrect field" in folded or "command error" in folded:
        raise ValueError(body.strip().splitlines()[-1][:240])
    if "::error::" in body:
        if SIMBAD_EMPTY in folded and "<html" not in folded:
            return []
        raise ValueError(body.strip().splitlines()[-1][:240])
    marker = "::data::"
    if marker not in body:
        raise ValueError("SIMBAD body has no data section")
    names = []
    for line in body.split(marker, 1)[1].splitlines():
        text = line.strip()
        if not text or text.startswith("::"):
            continue
        if "|" not in text:
            raise ValueError("SIMBAD row is not name | types")
        names.append(text.split("|", 1)[0].strip())
    return names


def query_vsx(ra: float, dec: float, radius_arcsec: float) -> dict:
    radius_deg = radius_arcsec / 3600.0
    query = urllib.parse.urlencode(
        {
            "view": "api.list",
            "ra": f"{ra:.6f}",
            "dec": f"{dec:.6f}",
            "radius": f"{radius_deg:.8f}",
            "format": "xml",
        }
    )
    url = f"{VSX_URL}?{query}"
    code, body = fetch(url)
    if code != 200 or not body.lstrip().startswith("<?xml"):
        return service("VSX", "down", 0, [], url, f"HTTP {code}")
    try:
        names = [name for name in parse_vsx_xml(body) if name]
    except (ET.ParseError, ValueError) as exc:
        return service("VSX", "down", 0, [], url, str(exc))
    return service("VSX", "ok", len(names), names, url)


def query_simbad(ra: float, dec: float, radius_arcsec: float) -> dict:
    script = (
        "output script=off\n"
        'format object "%IDLIST(1) | %OTYPELIST(S)"\n'
        f"query coo {ra:.6f} {dec:+.6f} radius={radius_arcsec:g}s\n"
    )
    url = SIMBAD_URL + "?script=" + urllib.parse.quote(script)
    code, body = fetch(url)
    if code != 200:
        return service("SIMBAD", "down", 0, [], url, f"HTTP {code}")
    try:
        names = parse_simbad(body)
    except ValueError as exc:
        return service("SIMBAD", "down", 0, [], url, str(exc))
    return service("SIMBAD", "ok", len(names), names, url)


def query_vizier(name: str, source: str, out_column: str, ra: float, dec: float, radius_arcsec: float) -> dict:
    coord = f"{ra:.6f} {dec:+.6f}"
    query = urllib.parse.urlencode(
        {
            "-source": source,
            "-c": coord,
            "-c.rs": f"{radius_arcsec:g}",
            "-out.max": "20",
            "-out": out_column,
        }
    )
    url = f"{VIZIER_URL}?{query}"
    code, body = fetch(url)
    if code != 200:
        return service(name, "down", 0, [], url, f"HTTP {code}")
    try:
        names = parse_vizier_tsv(body, expected_source=source, expected_column=out_column)
    except ValueError as exc:
        return service(name, "down", 0, [], url, str(exc))
    return service(name, "ok", len(names), names, url)


def search(ra: float, dec: float, radius_arcsec: float) -> dict:
    return {
        "queried_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "ra_deg": ra,
        "dec_deg": dec,
        "radius_arcsec": radius_arcsec,
        "services": [
            query_vsx(ra, dec, radius_arcsec),
            query_simbad(ra, dec, radius_arcsec),
            query_vizier("VizieR VSX", "B/vsx/vsx", "Name", ra, dec, radius_arcsec),
            query_vizier("VizieR GCVS", "B/gcvs/gcvs_cat", "GCVS", ra, dec, radius_arcsec),
        ],
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Write a VSX literature file for one position.")
    parser.add_argument("--ra", type=float, required=True, help="J2000 right ascension in degrees")
    parser.add_argument("--dec", type=float, required=True, help="J2000 declination in degrees")
    parser.add_argument("--radius-arcsec", type=float, default=60)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv[1:])
    if not (0 <= args.ra < 360) or not (-90 <= args.dec <= 90) or args.radius_arcsec <= 0:
        print("coordinates or radius are out of range", file=sys.stderr)
        return 1
    payload = search(args.ra, args.dec, args.radius_arcsec)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    for item in payload["services"]:
        print(f"{item['name']}\t{item['status']}\t{item['hits']}\t{item['note']}")
    if any(item["status"] != "ok" for item in payload["services"]):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
