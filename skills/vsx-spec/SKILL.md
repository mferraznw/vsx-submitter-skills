---
name: vsx-spec
description: Obligation list, packet fields, and checkers for an AAVSO VSX draft. Use when another VSX skill needs a bibcode, a limit, a script path, or the submission JSON fields. This is the only place those facts are written down.
---

# VSX spec

Read [`references/obligations.json`](references/obligations.json) for page URLs, numeric limits, plot types, the remark warning length, literature services, and survey bibcodes. The reviewed date is the `reviewed` field. Don't copy the bibcode table into another skill.

Scripts, standard library only:

- `scripts/self_test.py` exits 0 on the offline fixtures. No network. It refreshes `queried_at` on the copies it checks.
- `scripts/search_literature.py --ra DEGREES --dec DEGREES --out literature.json` writes the literature file. The default radius is `pack.min_radius_arcsec`. Exit 0 when every service parsed. Exit 2 when any service is down. Exit 1 on a bad argument.
- `scripts/check_submission.py submission.json` prints `rule_id`, severity, `aavso` or `pack`, and a message. Exit 1 when any severity is `fail`.

The checker resolves `literature_file` and `witness_file` next to the submission file. The name is relative to `submission.json`. A star value wins over the packet. It doesn't submit, email, or post.

## Packet

```json
{
  "submitter_status": "new",
  "submitted_this_week": 0,
  "unapproved_submissions": 0,
  "open_drafts": 0,
  "oldest_open_draft_days": 0,
  "agent_sent_mail": false,
  "literature_file": "literature.json",
  "witness_file": "witness.json",
  "stars": []
}
```

`submitter_status` is `new` or `returning`. `submitted_this_week`, `unapproved_submissions`, and `open_drafts` are integers of 0 or more. For `new`, `unapproved_submissions` must be 0 and the star count must equal `limits.new_user_stars`. The weekly cap is `limits.weekly_cap` for both statuses, counting `submitted_this_week` plus the stars in this packet. `open_drafts` counts drafts already saved at VSX and doesn't include this packet. It must be under `limits.max_open_drafts`.

`agent_sent_mail` true fails the pack rule `staff_mail`. The old key `contacted_staff` isn't read. Omit `oldest_open_draft_days` when there's no open draft. A present value must be an integer of 0 or more. An age at or above `limits.draft_days` minus 7 warns.

Two stars that share a name, or a position within `pack.coordinate_match_deg`, fail `duplicate_star`.

## Star

`name`, `ra_deg`, `dec_deg`, `position_catalog`, `in_gaia`, `variability_type`, `max_mag`, `min_mag`, `min_is_amplitude`, `amplitude_passband`, `passband`, `remarks`, `references` as `[{"bibcode": "..."}]`, `surveys_used`, `survey_ids`, `plots` as `[{"role": "jd|phase|finding", "format": "png", "filename": "jd.png"}]`, `finding_chart_required`, `discovery_claim`, `airmass_checked`, `object_class`, `campaign_exception`, `historical_exception`, `period_days`, `epoch_jd`.

`discovery_claim` must be a boolean. Omitting it fails closed, and the checker treats the star as a discovery.

`position_catalog` matches `gaia_release_pattern` unless `in_gaia` is false. Then any non-blank catalog name is enough.

`surveys_used` must be a list. Use `[]` when no survey was used. `references`, when present, must be a list. A string or a number fails, and isn't read as separate characters.

A star may set its own `literature_file` and `witness_file`. That value wins over the packet.

When `min_is_amplitude` is true, `min_mag` is a positive amplitude, `max_mag` is the catalog mean, and `amplitude_passband` is required. Otherwise `max_mag` is the brighter, smaller number. `clear` and `unfiltered` fail as the maximum-magnitude passband. Other unfiltered passbands are the exact strings in `unfiltered_passbands`, compared case-sensitively. They need `airmass_checked` true on the range, or on `amplitude_passband` when that value is unfiltered.

`object_class` is `galactic`, or `globular-cluster` or `extragalactic` only when `campaign_exception` or `historical_exception` is true. Open-cluster members are galactic.

`period_days` null, or an omitted period, means there's no period. A positive period needs `epoch_jd` and a plot with `role` `phase`. `epoch_jd` below `pack.epoch_jd_warn_below` warns. Role `jd` is required when there's no period. A JD plot on a periodic star is optional and warns when it's missing. Add `role` `finding` when `finding_chart_required` is true.

Plot types are every suffix of the filename, plus `format`. No type at all fails. A type in `plot_formats_forbidden` fails. Any other type outside `plot_formats_allowed` warns.

Remarks follow `vsx-remarks`: several facts, or none. A URL or a bibcode fails `remark_reference`. A spaced dash used as a break warns (`remark_dash`), and a dash between two numbers is a range. Essay phrases fail. Length above `pack.remark_warn_words` warns. AAVSO didn't publish a word cap.

`survey_ids` keys match `surveys_used` or the `key` in the obligations table. Each unknown survey needs its own bibcode that isn't already in the FAQ table. Names in `do_not_alias` aren't aliases. Confirm with the editors before aliasing them.

## Literature file

`queried_at`, `ra_deg`, `dec_deg`, `radius_arcsec`, and `services`. Each service has `name`, `status` (`ok` or `down`), `hits`, `names`, `types`, `url`, `note`. `types` lines up with `names`. `hits` includes a row whose name is empty. The search script stores at most 20 names and types.

`services` must include every `name` in `literature_services`. `radius_arcsec` must be at least `pack.min_radius_arcsec`. `queried_at` must be within `pack.literature_max_age_days`. The file's coordinates must match the star within `pack.coordinate_match_deg`, with right ascension wrapped at 0/360 and scaled by cos(dec). A parsed empty body is `status` `ok` and `hits` 0. `status` `down` is a failed search. On VSX, a non-XML HTTP 200 says the body isn't XML. A non-200 response still notes the code.

## Witness file

`same_pass` (false), `plot` (a plot filename), `bibcodes_checked`, `literature_file` (the same path this star uses), `prior_hits_reviewed`, `clearance`, `note`.

A discovery with hits needs `prior_hits_reviewed` true, `clearance` equal to `not_previously_published`, and a `note` at least `pack.witness_note_min_chars` long that says why no hit is a prior report of this star's variability.

## Fixtures

`examples/good.json` is a revision, with `discovery_claim` false. `examples/discovery-clean.json` and `examples/discovery-cleared.json` pass. `examples/bad.json`, `examples/prior-hits.json`, and `examples/discovery-blocked.json` fail. `examples/blank.json` is an empty star. The committed literature files keep a snapshot `queried_at`. `self_test.py` refreshes that stamp on its copies because `pack.literature_max_age_days` is short.
