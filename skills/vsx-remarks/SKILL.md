---
name: vsx-remarks
description: Write the AAVSO VSX remark as a leftover fact. Use when drafting VSX remarks, shortening an AI remark, or removing essay language from a variable-star submission. The phrase list lives in the checker, not here.
---

# VSX remarks

If `../vsx-spec` is missing, stop. Install the whole repo, `mferraznw/vsx-submitter-skills`.

Sebastian Otero, on the AAVSO forum, 27 Jul 2026: "Remarks are only meant to show information about the star or the photometry that couldn't be accommodated in the form fields."

Write the fact that does not fit in the form fields. Period, epoch, range, passband, and survey id belong in their fields.

The checker in `../vsx-spec/scripts/check_submission.py` rejects the essay phrases in `REMARK_PHRASES`, and it rejects an em dash, an en dash, or ` -- ` used as a break. Use a comma, a period, or a colon.

A remark longer than `pack.remark_warn_words` in `obligations.json` is a warning. AAVSO did not publish a word cap. Do not invent one. Do not force contractions into a catalog remark.

Do not open with a self-description, a hope, a conclusion, or a method paragraph.
