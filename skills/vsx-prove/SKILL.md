---
name: vsx-prove
description: Check the numbers and plots on one AAVSO VSX star before it is filed. Use for a VSX position, period, epoch, phase plot, magnitude range, survey bibcode, survey id, finding chart, or unfiltered photometry. Reads obligations.json and does not restate the bibcode table.
---

# VSX prove

If `../vsx-spec` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

Build one star object. The field names live in `vsx-spec`. The limits and bibcodes live in `../vsx-spec/references/obligations.json`. Copy a survey bibcode from that file. Do not type one from memory.

Before `vsx-gate`:

- `position_catalog` names the Gaia release used. Guidelines name Gaia EDR3 and say a later Gaia release supersedes it. If the star is not in Gaia, set `in_gaia` false and name the catalog that supplied the coordinates.
- `object_class` is `galactic`, unless `campaign_exception` is true.
- `max_mag` is the brighter number, so it is smaller than `min_mag`. When `min_is_amplitude` is true, `min_mag` is the amplitude and `max_mag` is the mean.
- A period needs `period_days` above 0, an `epoch_jd`, and a plot with `role` `phase`. A star with no period needs a plot with `role` `jd`. A JD plot on a periodic star is optional.
- Add `role` `finding` when `finding_chart_required` is true.
- Plot types come from `plot_formats_allowed` and `plot_formats_forbidden`. A FITS or BMP file fails. Any other extension outside the allowed list warns. There is no byte cap in the checker.
- Each entry in `surveys_used` needs that row's bibcode in `references` and the survey's own identifier in `survey_ids`. A survey missing from the table still needs its identifier. A real bibcode that is not one of the used known surveys turns that row into a warning for a person to confirm. Without that bibcode the checker fails.
- An unfiltered passband is any value in `unfiltered_passbands`. It needs `airmass_checked` true only after an airmass plot was inspected.

A periodic survey star needs the period, the epoch, and the phase plot. An irregular survey star needs a JD plot. A paste of the survey light curve is not that plot.
