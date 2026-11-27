---
name: vsx-remarks
description: Write AAVSO VSX remarks from information the form fields don't already record. Use when drafting VSX remarks, shortening an AI remark, or removing essay language from a variable-star submission. The phrase list is in the checker, not here.
---

# VSX remarks

`$VSX_SPEC` is the `vsx-spec` directory installed next to this skill. If `$VSX_SPEC` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

Sebastian Otero, on the AAVSO forum, 27 Jul 2026: "Remarks are only meant to show information about the star or the photometry that couldn’t be accomodated in the form fields."

Write only information about the star or the photometry that the form fields cannot hold. That may be several facts or none. If everything fits, leave remarks empty. Period, epoch, range, passband, and survey id belong in their fields.

The checker in `$VSX_SPEC/scripts/check_submission.py` rejects the essay phrases in `REMARK_PHRASES`. It warns when an em dash, an en dash, or two hyphens have spaces around them and are used as a break. A dash between two numbers is a range. Use a comma, a period, or a colon. A URL or a bibcode in the remark fails. The FAQ says references go in the reference fields.

A remark longer than `pack.remark_warn_words` in `obligations.json` is a warning. AAVSO didn't publish a word cap. Don't invent one. Don't force contractions into a catalog remark.

Don't describe the search. Don't justify or explain the method anywhere in the remark. Don't add a self-description, a hope, or a conclusion.
