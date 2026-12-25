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

## Each release

1. Set the version in `grantdiff/__init__.py` and update the changelog. Confirm that every check passes on main. A version number can never be reused on PyPI.
2. Open **Actions → Publish package → Run workflow**, keep the main branch and choose `testpypi`.
3. Check the project page on TestPyPI, including the banner and links.
4. Run the workflow again and choose `pypi`.
5. In a clean environment, run `pip install grantdiff` and then `grantdiff --version`.
6. Tag the same commit, for example `v0.5.0`, and put the date in the changelog heading.
7. After the first release, change the README install step to `pip install grantdiff` and the action example to `@v0.5.0`.

If you rename the repository, update the publisher on both sites first.
