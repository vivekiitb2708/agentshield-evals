# Publish a release

Only the repository owner can do this. No password or token is stored in GitHub. Setup follows [PyPI's trusted publishing guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) (checked 2026-12-25).

## One-time setup

1. Create accounts on [test.pypi.org](https://test.pypi.org) and [pypi.org](https://pypi.org). They are separate sites.
2. On each site, open **Publishing** in the account sidebar and add a GitHub publisher:

   | Field | Value |
   |---|---|
   | PyPI project name | `grantdiff` |
   | Owner | `vivekiitb2708` |
   | Repository name | `agentshield-evals` |
   | Workflow name | `publish.yml` |
   | Environment name | `testpypi` on TestPyPI, `pypi` on PyPI |

This does not reserve the name. The name is yours only after the first successful publish.

## Before a release

```bash
python scripts/fixtures.py && python build.py && python scripts/demos.py && git diff --exit-code
python -m unittest discover -s tests
ruff check . && mypy && python benchmark/run.py --check
node scripts/check_site.js
```

To build the package. With a fixed date, two builds give an identical wheel. The source archive can still differ in its file times:

```bash
export SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
pyproject-build && python -m twine check --strict dist/*
```

## Each release

1. Set the version in `grantdiff/__init__.py`, put the date in the changelog heading, and merge. Confirm that every check passes on main. A version number can never be reused on PyPI.
2. Open **Actions → Publish package → Run workflow**, keep the main branch and choose `testpypi`. Check the page there.
3. Run it again and choose `pypi`. In a clean environment, run `pip install grantdiff` and then `grantdiff --version`.
4. Create a GitHub Release with the tag `v0.6.0` on the same commit. The README and website name this tag, so do this **before** you announce anything.

If you rename the repository, update the publisher on both PyPI sites first.

## GitHub Marketplace

The [requirements](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace) are a public repository, one `action.yml` at the root, a unique action name, two-factor authentication and the accepted Marketplace agreement. Two points to check:

- The name `grantdiff policy check` must not be taken. GitHub tells you when you draft the release.
- GitHub asks that the repository only holds what the action needs. This one also holds the Python package. If that is refused, publish the action from a small separate repository that installs grantdiff from PyPI.

Open `action.yml` on GitHub, choose **Draft a release**, select **Publish this Action to the GitHub Marketplace**, and pick the Security category.

## Website

Set **Settings → Pages → Source** to GitHub Actions, then run **Publish evaluation lab**. It publishes the `site` folder: the landing page, three demo reports and the original lab.

## Hugging Face Space

Create a Space with the **Static** SDK. Copy in everything from `site/` and the `README.md` from `deploy/huggingface/`, which holds the Space settings. No secrets, hardware or build step are needed.
