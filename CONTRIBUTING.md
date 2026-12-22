# Contributing a control

1. Describe a specific allowed operation and a closely matched forbidden operation.
2. Add synthetic event pairs with explicit labels to `scripts/fixtures.py`. Keep existing IDs stable. Document any changed denominators in the study, builder, tests and README.
3. Regenerate with `python scripts/fixtures.py` and `python build.py`. Update policy behavior separately from expected labels.
4. Run `python -m unittest discover -s tests -v`. Include before and after error counts with the pull request.
5. Keep integrations offline. Exclude credentials, real user records and live target details.
