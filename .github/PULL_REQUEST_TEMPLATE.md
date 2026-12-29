## Summary

<!-- What user problem does this solve, and what changed? Keep it focused. -->

Closes #<!-- issue number, if any -->

## Changes

-

## Verification

<!-- Report actual commands and results. State clearly what was not verified. -->

- [ ] `.\.venv\Scripts\python.exe -m compileall -q main.py services ui tests scripts`
- [ ] `.\.venv\Scripts\python.exe main.py --version`
- [ ] `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` — `___` tests passed
- [ ] Added or updated regression tests for the changed behavior (or explained why none apply)
- [ ] Relevant real-GUI or audio check performed, or not applicable — describe:

## Notes

<!-- Screenshots/theme notes, known limitations, follow-up work, or reviewer context. -->

## Checklist

- [ ] The change is scoped and contains no unrelated refactors or generated caches.
- [ ] Behavior stays local-first and uses real controls; no telemetry, accounts, or network calls were added.
- [ ] User-facing behavior, setup, screenshots, or changelog entries were updated where needed.
- [ ] No Microsoft-proprietary assets, real user `state.json`, secrets, or personal data are included.
- [ ] Any new third-party code/data has its source and license recorded in `THIRD_PARTY_NOTICES.md`.
- [ ] I reviewed any AI-assisted work and agree my contribution is provided under the project's MIT License.
