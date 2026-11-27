---
name: vsx-witness
description: Second pass on an AAVSO VSX draft. Use after the star, the literature file, and the plots exist, and before the submission gate. Checks the plot file, the survey bibcodes, and any literature hits. The authoring pass cannot witness itself.
---

# VSX witness

If `../vsx-spec` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

This pass is not the pass that wrote the draft. Set `same_pass` to false. If you wrote the draft in this same pass, stop and ask for a separate pass.

Write the witness file named by the packet's `witness_file`. The keys are listed in `vsx-spec`. Point `literature_file` at the same path the packet uses.

Then:

- Open the plot file named in `plot`. It has to be one of the packet's plot filenames. Confirm the JD axis on the `jd` plot, and the phase axis on the `phase` plot when a period is set.
- For each `surveys_used` entry, open the paper for that row's bibcode in `obligations.json` and add the bibcode to `bibcodes_checked`.
- If `discovery_claim` is true and any service with `status` `ok` has `hits` above 0, read those names. Set `prior_hits_reviewed` true, `clearance` to `not_previously_published`, and `note` to at least `pack.witness_note_min_chars` in `obligations.json`, saying why those hits are not this star. If you cannot say that, drop the discovery claim.

A service with `status` `down` is not a clean field. Do not treat it as zero hits.
