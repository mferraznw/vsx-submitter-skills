---
name: vsx-welcome
description: Start a single AAVSO VSX draft. Use when someone says submit to VSX, new VSX star, VSX onboard, onboard a VSX submitter, or starts a variable-star submission. Runs the offline self-test, names the other skills in order, and stops after the checker passes.
---

# VSX welcome

This pack checks a draft before a person files it. It isn't an AAVSO product. It doesn't file, email staff, or post about the queue.

`$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. The shell's working directory is the draft directory, not the skill directory.

```bash
python3 "$VSX_SPEC/scripts/self_test.py"
```

If that script is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`. One skill folder doesn't include the checker.

## Read first

Open the pages named in `$VSX_SPEC/references/obligations.json` under `sources.guidelines`, `sources.faq`, `sources.forum`, and `sources.blog`. Then work in this order:

1. `vsx-sources` writes the literature file.
2. `vsx-prove` checks the numbers, the plots, and the survey ids.
3. `vsx-remarks` writes the remark.
4. `vsx-witness` is a second pass.
5. `vsx-gate` runs the checker.

The obligation list, the bibcodes, and the packet fields are in `vsx-spec`. Don't copy that table into the draft.

## Until the first approval

A new submitter prepares one submission and waits until that submission is approved. The count is `limits.new_user_stars`, and `unapproved_submissions` has to be 0. Both are in `obligations.json`, and the packet fields are in `vsx-spec`. After the checker exits 0, stop. The person files the form. You wait.
