---
name: vsx-witness
description: Second pass on an AAVSO VSX draft. Use after the star, the literature file, and the plots exist, and before the submission gate. Checks the plot file, the survey bibcodes, and any literature hits. The authoring pass can't witness itself.
---

# VSX witness

`$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. If `$VSX_SPEC` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

This pass isn't the pass that wrote the draft. Set `same_pass` to false. If you wrote the draft in this same pass, stop and ask for a separate pass.

Write the witness file named on the star when the star sets `witness_file`. Otherwise use the packet's `witness_file`. The value is a file name relative to `submission.json`. The keys are listed in `vsx-spec`. Point `literature_file` at the same path this star uses.

Then:

- Open the plot file named in `plot`. It has to be one of this star's plot filenames.
- On a light curve, brightest is at the top and faintest is at the bottom.
- A phase plot starts at phase 0 on the stated epoch and shows more than one cycle.
- In a combined plot, the surveys are distinguishable.
- A finding chart shows north, east, and a scale. Allowed types are `plot_formats_allowed`. Types in `plot_formats_forbidden` fail.
- For each `surveys_used` entry that has a row in `obligations.json`, open that row's paper and add the bibcode to `bibcodes_checked`.
- If `discovery_claim` is true and any service with `status` `ok` has `hits` above 0, read `names` and `types`. Set `prior_hits_reviewed` true, `clearance` to `not_previously_published`, and `note` to at least `pack.witness_note_min_chars`, saying why no hit is a prior report of this star's variability. If you can't say that, drop the discovery claim.

A service with `status` `down` isn't a clean field. Don't treat it as zero hits.
