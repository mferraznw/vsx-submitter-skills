---
name: vsx-prove
description: Check the numbers and plots on one AAVSO VSX star before it's filed. Use for a VSX position, period, epoch, phase plot, magnitude range, survey bibcode, survey id, finding chart, or unfiltered photometry. Reads obligations.json and doesn't restate the bibcode table.
---

# VSX prove

`$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. If `$VSX_SPEC` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

Build one star object. The field names, and the period, phase, and JD rules, are in `vsx-spec`. The limits and bibcodes are in `$VSX_SPEC/references/obligations.json`. Copy a survey bibcode from that file. Don't type one from memory.

Before `vsx-gate`:

- `position_catalog` has to match `gaia_release_pattern` when `in_gaia` isn't false. Guidelines name Gaia EDR3 and say a later Gaia release supersedes it. DR2, a bare "Gaia", and a note such as "not in Gaia" don't match. If the star isn't in Gaia, set `in_gaia` false and name the catalog that supplied the coordinates.
- `object_class` is `galactic`. A globular-cluster or extragalactic object needs `campaign_exception` or `historical_exception` set to true. Open-cluster members are galactic.
- `max_mag` is the brighter number, so it's smaller than `min_mag`. When `min_is_amplitude` is true, `min_mag` is a positive amplitude, `max_mag` is the catalog mean, and `amplitude_passband` is the passband of that amplitude. `clear` and `unfiltered` aren't passbands for `max_mag`.
- Add `role` `finding` when `finding_chart_required` is true. The chart shows north, east, and a scale.
- A type in `plot_formats_forbidden` fails, including a doubled suffix such as `light.fits.gz`. A type outside `plot_formats_allowed` warns. A plot with no extension and no format fails. The checker has no byte cap.
- Each entry in `surveys_used` needs that row's bibcode in `references` and the survey's own identifier in `survey_ids`. A survey missing from the table needs its own bibcode, not a bibcode already in the FAQ table, and still needs its identifier. One extra bibcode covers one unknown survey. Names in `do_not_alias` aren't aliases of CRTS. Confirm with the editors before aliasing any of them.
- Unfiltered passbands are the exact strings in `unfiltered_passbands`. The comparison is case-sensitive. An unfiltered range, or an unfiltered `amplitude_passband`, needs `airmass_checked` true only after an airmass plot was inspected.
