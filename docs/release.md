# Release checklist

Publishing is a manual decision by the repository owner.

1. Merge the open pull requests and confirm that every check passes on main.
2. Confirm that `grantdiff` is still free on PyPI, and check for name conflicts elsewhere.
3. Download the `package` artifact from the main-branch run, or run `pyproject-build` (`python -m build` would run this repository's own build.py). Then run `python -m twine check --strict dist/*`.
4. Upload to TestPyPI, install it in a clean environment and run the sample project.
5. Upload to PyPI, then tag the same commit `v0.5.0` and change the changelog heading to the release date.
6. After publishing, change the README install command to `pip install grantdiff` and the action example to `@v0.5.0`.
