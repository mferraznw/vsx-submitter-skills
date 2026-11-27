# vsx-submitter-skills

`mferraznw/vsx-submitter-skills`

This is a submitter aid. It quotes the public AAVSO VSX pages and checks a draft before a person files it. It isn't an AAVSO product, and a wrong bibcode in this repo isn't AAVSO policy. The checker doesn't file, email, or post.

Sebastian Otero, [Artificial Intelligence and the Future of VSX](https://aavso.org/blog/ai-and-vsx/) (24 Nov 2026), is the post this pack answers.

Move the repo to an AAVSO organization only after the VSX editors accept the obligation list.

## Install

```bash
npx skills add mferraznw/vsx-submitter-skills
```

Install the whole repo. The checker, the literature search, and the obligation list are in `vsx-spec`. The other skills call those files as siblings.

Listing on skills.sh follows an install. The index can lag by days. Badge: <https://skills.sh/b/mferraznw/vsx-submitter-skills>

## Check a draft

Offline self-test, no network:

```bash
python3 skills/vsx-spec/scripts/self_test.py
```

Literature search for one position. The radius is arcseconds. The default is `pack.min_radius_arcsec` in `obligations.json`.

```bash
python3 skills/vsx-spec/scripts/search_literature.py \
  --ra 325.679 --dec 43.586 --out literature.json
```

Gate:

```bash
python3 skills/vsx-spec/scripts/check_submission.py submission.json
```

Exit 0 means nothing failed. Exit 1 prints `rule_id`, severity, source (`aavso` or `pack`), and the line that failed. A warning doesn't fail the run. `search_literature.py` exits 2 when any service is down, and it still writes the JSON.

Python 3 standard library only.

## Order

1. `vsx-welcome` runs the self-test and sets the order.
2. `vsx-sources` writes the literature file.
3. `vsx-prove` checks position, magnitudes, period, plots, and survey ids.
4. `vsx-remarks` writes only information the form fields don't already record. That may be several facts, or none.
5. `vsx-witness` is a second pass over the plots, the bibcodes, and the hits.
6. `vsx-gate` runs the checker. Then stop.

`vsx-spec` is where the obligation list, the packet fields, and the scripts are. A new submitter follows `limits.new_user_stars` and `unapproved_submissions` in that list. The person files the form. Wait for the moderator.

## Hosts

Service names, hosts, and VizieR tables are `literature_services` in [`skills/vsx-spec/references/obligations.json`](skills/vsx-spec/references/obligations.json). Checked 2026-11-27. The Strasbourg hosts `simbad.cds.unistra.fr` and `vizier.cds.unistra.fr` returned the CDS "Page unavailable" page that day. The script uses the `url` on each `literature_services` row. A parsed empty body is zero hits (`status` `ok`, `hits` 0). A failed query is `status` `down`. The checker never reads a failed query as "not previously published."

## What this checker doesn't enforce

The archive reply cited at `sources.file_note` (23 Jun 2020) is where Sebastian Otero said he thought supporting files were about 1 mb. He didn't state a hard byte limit. This checker doesn't enforce one.

Remarks longer than `pack.remark_warn_words` produce a warning. AAVSO didn't publish a word cap. Essay phrases are pack failures. A dash used as a break is a pack warning. A dash between two numbers is a range. Those dash and phrase rules aren't quoted AAVSO rules. A URL or a bibcode in the remark fails because the FAQ forbids references there.

## Sources

The page URLs and the survey bibcodes are in [`skills/vsx-spec/references/obligations.json`](skills/vsx-spec/references/obligations.json). Reviewed 2026-11-27. Read that file. Don't retype the bibcode table from memory.

Which example packets pass or fail is listed in `vsx-spec`.

## License

MIT. Copyright 2026 Mark Ferraz.
