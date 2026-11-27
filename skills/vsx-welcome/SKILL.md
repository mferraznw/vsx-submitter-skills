---
name: vsx-welcome
description: Start a single AAVSO VSX draft. Use when someone says submit to VSX, new VSX star, VSX onboard, onboard a VSX submitter, or starts a variable-star submission. Runs the offline self-test, names the other skills in order, and stops after one star.
---

# VSX welcome

This pack checks a draft before a person files it. It is not an AAVSO product. It does not file, email staff, or post about the queue.

Find this skill's directory, then run the offline self-test from the sibling skill. The shell's working directory is not the skill directory.

```bash
python3 ../vsx-spec/scripts/self_test.py
```

If `../vsx-spec/scripts/self_test.py` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`. One skill folder does not carry the checker.

## Read first

Open the pages named in `../vsx-spec/references/obligations.json` under `sources.guidelines`, `sources.faq`, `sources.forum`, and `sources.blog`. Then work in this order:

1. `vsx-sources` writes the literature file.
2. `vsx-prove` checks the numbers, the plots, and the survey ids.
3. `vsx-remarks` keeps the remark to a leftover fact.
4. `vsx-witness` is a second pass.
5. `vsx-gate` runs the checker.

The obligation list, the bibcodes, and the packet shape live in `vsx-spec`. Do not copy that table into the draft.

## One star

A new submitter prepares one star. `submitted_this_week` stays 0 until a moderator approves that star. After the checker exits 0, stop. The person files the form. You wait.
