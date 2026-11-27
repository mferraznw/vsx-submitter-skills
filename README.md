# vsx-submitter-skills

`mferraznw/vsx-submitter-skills`

This is a submitter aid. It quotes the public AAVSO VSX pages and checks a draft before a person files it. It is not an AAVSO product, and a wrong bibcode in this repo is not AAVSO policy. The checker does not file, email, or post.

Sebastian Otero, [Artificial Intelligence and the Future of VSX](https://aavso.org/blog/ai-and-vsx/) (24 Nov 2026), is the post this pack answers.

Move the repo to an AAVSO organization only after the VSX editors accept the obligation list.

## Install

```bash
npx skills add mferraznw/vsx-submitter-skills
```

Install the whole repo. The checker, the literature search, and the obligation list live in `vsx-spec`. The other skills call those files as siblings.

Listing on skills.sh follows an install. The index can lag by days. Badge: <https://skills.sh/b/mferraznw/vsx-submitter-skills>

## Check a draft

Offline self-test, no network:

```bash
python3 skills/vsx-spec/scripts/self_test.py
```

Literature search for one position. Radius is arcseconds. Default is 60.

```bash
python3 skills/vsx-spec/scripts/search_literature.py \
  --ra 325.679 --dec 43.586 --radius-arcsec 60 --out literature.json
```

Gate:

```bash
python3 skills/vsx-spec/scripts/check_submission.py submission.json
```

Exit 0 means nothing failed. Exit 1 prints `rule_id`, severity, source (`aavso` or `pack`), and the line that failed. A warning does not fail the run. `search_literature.py` exits 2 when any service is down, and it still writes the JSON.

Python 3 standard library only.

## Order

1. `vsx-welcome` runs the self-test and sets the order.
2. `vsx-sources` writes the literature file.
3. `vsx-prove` checks position, magnitudes, period, plots, and survey ids.
4. `vsx-remarks` keeps the remark to a leftover fact.
5. `vsx-witness` is a second pass over the plots, the bibcodes, and the hits.
6. `vsx-gate` runs the checker. Then stop.

`vsx-spec` holds the obligation list, the packet shape, and the scripts. One star. The person files the form. Wait for the moderator.

## Hosts checked on 2026-11-27

| Service | Host |
| --- | --- |
| VSX | `https://vsx.aavso.org` |
| SIMBAD | `https://simbad.cfa.harvard.edu` |
| VizieR VSX | `https://vizier.cfa.harvard.edu`, table `B/vsx/vsx`, column `Name` |
| VizieR GCVS | `https://vizier.cfa.harvard.edu`, table `B/gcvs/gcvs_cat`, column `GCVS` |

The Strasbourg hosts `simbad.cds.unistra.fr` and `vizier.cds.unistra.fr` returned the CDS "Page unavailable" page that day. The script uses the CFA mirrors above. A parsed empty body is zero hits (`status` `ok`, `hits` 0). A failed query is `status` `down`. The checker never reads a failed query as "not previously published."

## What this checker does not enforce

Sebastian Otero wrote that he thought supporting files were about 1 mb. He did not state a hard byte limit. This checker does not enforce one.

Remarks longer than `pack.remark_warn_words` in `obligations.json` produce a warning. AAVSO did not publish a word cap. Essay phrases and a dash used as a break are pack failures. They are not quoted AAVSO rules.

## Sources

The page URLs and the survey bibcodes live in [`skills/vsx-spec/references/obligations.json`](skills/vsx-spec/references/obligations.json). Reviewed 2026-11-27. Read that file. Do not retype the bibcode table from memory.

`examples/good.json` is a revision fixture (`discovery_claim` false). It is not a discovery claim.

## License

MIT. Copyright 2026 Mark Ferraz.
