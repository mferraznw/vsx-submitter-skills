---
name: vsx-gate
description: Run the AAVSO VSX submission checker and stop. Use when a VSX draft is ready to check, when a gate or obligation check is requested, or after the witness file exists. Doesn't file the form, send mail, or post to the forum.
---

# VSX gate

`$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. `$DRAFT` is the draft directory. `submission.json` stays in the draft directory. Pass that draft path to the checker. Don't copy the draft into the skill folder.

```bash
python3 "$VSX_SPEC/scripts/check_submission.py" "$DRAFT/submission.json"
```

If that script is missing, install the whole repo `mferraznw/vsx-submitter-skills`.

Exit 0 means no failure. Exit 1 prints one line per finding: `rule_id`, severity, source, message. `source` is `aavso` for a rule taken from the public pages, and `pack` for a rule this repo added. Fix each `fail`. A `warn` doesn't fail the command.

The checker loads `references/obligations.json` from its own `vsx-spec` directory. It doesn't submit, email, or post.

Limits for a new submitter, the weekly cap, and open drafts are `limits` in that file. The packet fields are in `vsx-spec`. After exit 0, stop. The person files the form and waits for the moderator. Don't send a queue-status note, and don't write to AAVSO staff from this pack.

Which fixtures pass or fail is listed in `vsx-spec`.
