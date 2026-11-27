---
name: vsx-gate
description: Run the AAVSO VSX submission checker and stop. Use when a VSX draft is ready to check, when a gate or obligation check is requested, or after the witness file exists. Does not file the form, send mail, or post to the forum.
---

# VSX gate

Find this skill's directory. `submission.json` stays in the draft directory. Pass that draft path to the checker. Do not copy the draft into the skill folder.

```bash
python3 "$VSX_SPEC/scripts/check_submission.py" "$DRAFT/submission.json"
```

`$VSX_SPEC` is the `vsx-spec` directory next to this skill. `$DRAFT` is the draft directory. If that script is missing, install the whole repo `mferraznw/vsx-submitter-skills`.

Exit 0 means no failure. Exit 1 prints one line per finding: `rule_id`, severity, source, message. `source` is `aavso` for a rule taken from the public pages, and `pack` for a rule this repo added. Fix each `fail`. A `warn` does not fail the command.

The script reads `../vsx-spec/references/obligations.json`. It does not submit, email, or post.

A new submitter's packet has one star and `submitted_this_week` 0. After exit 0, stop. The person files the form and waits for the moderator. Do not send a queue-status note, and do not write to AAVSO staff from this pack.

`examples/good.json` is a revision fixture, not a discovery. `examples/discovery-clean.json` and `examples/discovery-cleared.json` are expected to pass. `examples/bad.json`, `examples/prior-hits.json`, and `examples/discovery-blocked.json` are expected to fail.
