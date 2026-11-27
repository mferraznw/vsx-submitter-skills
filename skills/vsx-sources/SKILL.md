---
name: vsx-sources
description: Search VSX, SIMBAD, and VizieR before an AAVSO VSX submission. Use when a draft needs a literature check, a discovery claim, a prior-publication check, or a cone search around a variable star. Writes literature.json and fails closed when a service is down.
---

# VSX sources

Run this once per star. Find this skill's directory, then run the sibling script by that path. Keep the shell on the draft directory, and write `--out` inside the draft, so the JSON is not written into the installed skill.

```bash
python3 "$VSX_SPEC/scripts/search_literature.py" \
  --ra RA_DEG --dec DEC_DEG --radius-arcsec 60 \
  --out "$DRAFT/literature.json"
```

`$VSX_SPEC` is the `vsx-spec` directory next to this skill. `$DRAFT` is the draft directory. If that script is missing, stop. Install the whole repo `mferraznw/vsx-submitter-skills`.

`--ra` and `--dec` are J2000 degrees. The radius is arcseconds. The script chooses the hosts.

Put the output path on the packet as `literature_file`.

Exit 0 means every service returned a parsed body. Exit 2 means at least one service is `status` `down`. The JSON is written either way. Exit 1 is a bad argument.

A parsed empty body is zero hits (`status` `ok`, `hits` 0). A down service is a failed search. Do not rewrite it as zero hits, and do not tell the submitter the star is unpublished. `vsx-gate` blocks a discovery claim while any service is down.

Read `names` in the file. Those strings are what the catalogs returned. The checker does not decide that a hit is a different star. That judgment is the witness pass.
