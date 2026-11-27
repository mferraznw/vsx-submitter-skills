---
name: vsx-spec
description: Obligation list, packet shape, and checkers for an AAVSO VSX draft. Use when another VSX skill needs a bibcode, a limit, a script path, or the submission JSON shape. This is the only home for those facts.
---

# VSX spec

Read [`references/obligations.json`](references/obligations.json) for page URLs, numeric limits, plot types, the remark warning length, and survey bibcodes. Reviewed date is the `reviewed` field. Do not copy the bibcode table into another skill.

Scripts, standard library only:

- `scripts/self_test.py` exits 0 on the offline fixtures. No network.
- `scripts/search_literature.py --ra DEGREES --dec DEGREES --radius-arcsec N --out literature.json` writes the literature file. Exit 0 when every service parsed. Exit 2 when any service is down. Exit 1 on a bad argument.
- `scripts/check_submission.py submission.json` prints `rule_id`, severity, `aavso` or `pack`, and a message. Exit 1 when any severity is `fail`.

The checker resolves `literature_file` and `witness_file` next to the submission file. It does not submit, email, or post.

## Packet

```json
{
  "submitter_status": "new",
  "submitted_this_week": 0,
  "open_drafts": 0,
  "oldest_open_draft_days": 0,
  "contacted_staff": false,
  "literature_file": "literature.json",
  "witness_file": "witness.json",
  "stars": []
}
```

`submitter_status` is `new` or `returning`. `submitted_this_week` and `open_drafts` are integers. `contacted_staff` true fails the pack rule `staff_mail`. Omit `oldest_open_draft_days` when there is no open draft.

## Star

`name`, `ra_deg`, `dec_deg`, `position_catalog`, `in_gaia`, `variability_type`, `max_mag`, `min_mag`, `min_is_amplitude`, `passband`, `remarks`, `references` as `[{"bibcode": "..."}]`, `surveys_used`, `survey_ids`, `plots` as `[{"role": "jd|phase|finding", "format": "png", "filename": "jd.png"}]`, `finding_chart_required`, `discovery_claim`, `airmass_checked`, `object_class`, `campaign_exception`, `period_days`, `epoch_jd`.

A star may set its own `literature_file` and `witness_file`. That value wins over the packet.

When `min_is_amplitude` is true, `min_mag` is a positive amplitude and `max_mag` is the mean. Otherwise `max_mag` is the brighter, smaller number. Unfiltered passbands are `unfiltered_passbands`.

Role `phase` is required when `period_days` is above 0, with `epoch_jd`. Role `jd` is required when there is no period. A JD plot on a periodic star is optional.

`survey_ids` keys match `surveys_used` or the `key` in the obligations table.

## Literature file

`queried_at`, `ra_deg`, `dec_deg`, `radius_arcsec`, and `services`. Each service has `name`, `status` (`ok` or `down`), `hits`, `names`, `url`, `note`.

`services` must include every name in `required_services`. The file's coordinates must match the star within `pack.coordinate_match_deg`. A parsed empty body is `status` `ok` and `hits` 0. `status` `down` is a failed search.

## Witness file

`same_pass` (false), `plot` (a plot filename), `bibcodes_checked`, `literature_file` (the same path this star uses), `prior_hits_reviewed`, `clearance`, `note`.

A discovery with hits needs `prior_hits_reviewed` true, `clearance` equal to `not_previously_published`, and a `note` at least `pack.witness_note_min_chars` long. Fixtures live in `examples/`. `good.json` is a revision, with `discovery_claim` false. `discovery-clean.json` and `discovery-cleared.json` pass. `prior-hits.json` and `discovery-blocked.json` fail.
