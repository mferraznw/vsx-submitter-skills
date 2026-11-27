---
name: vsx-sources
description: Search VSX, SIMBAD, and the VizieR tables in literature_services before an AAVSO VSX submission. Use when a draft needs a literature check, a discovery claim, a prior-publication check, or a cone search around a variable star. Writes literature.json and fails closed when a service is down.
---

# VSX sources

Run this once per star. `$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. `$DRAFT` is the draft directory. Keep the shell on the draft directory, and write `--out` inside the draft, so the JSON isn't written into the installed skill.

```bash
python3 "$VSX_SPEC/scripts/search_literature.py" \
  --ra RA_DEG --dec DEC_DEG \
  --out "$DRAFT/literature.json"
```

If that script is missing, stop. Install the whole repo `mferraznw/vsx-submitter-skills`.

`--ra` and `--dec` are J2000 degrees. The radius is arcseconds. Omit `--radius-arcsec` to use `pack.min_radius_arcsec`. Pass a larger radius to search a wider area. The checker fails a file under that minimum.

The script queries every row in `literature_services`. That list is the only list of service names, hosts, and VizieR tables. Rows with `vsx_derived` true repeat catalogs already in VSX. The other VizieR rows, including ATLAS variables and Gaia DR3 variables, are separate searches, and every row is required. Catalogs beyond those rows stay with the person.

Set `literature_file` to the file name relative to `submission.json`. When the packet has more than one star, set that name on the star. A star value wins over the packet. An absolute path fails the checker.

Exit 0 means every service returned a parsed body. Exit 2 means at least one service is `status` `down`. The JSON is written either way. Exit 1 is a bad argument.

A parsed empty body is zero hits (`status` `ok`, `hits` 0). A down service is a failed search. Don't rewrite it as zero hits, and don't tell the submitter the star is unpublished. `vsx-gate` blocks a discovery claim while any required service is down.

Each service object has `names` and `types` in the same order. `hits` counts every row, including a row with an empty name. The script stores at most 20 of each list. Read both lists. The checker doesn't decide that a hit is a different star. That judgment is the witness pass.
