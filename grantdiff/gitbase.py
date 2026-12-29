"""Read an earlier version of the project from git, without touching the working tree."""
from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


def git(*args: str, cwd: Path, env: dict[str, str] | None = None) -> str:
    try:
        done = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True,
                              encoding="utf8", errors="replace", timeout=300)
    except FileNotFoundError:
        raise ValueError("--base-ref needs git on your PATH") from None
    except subprocess.TimeoutExpired:
        raise ValueError(f"git {args[0]} took too long") from None
    if done.returncode:
        raise ValueError(f"git {args[0]} failed: {done.stderr.strip()[:500]}")
    return done.stdout.strip()


@dataclass(frozen=True)
class Base:
    """A copy of the whole project at one commit."""
    ref: str
    commit: str
    root: Path      # the real project
    folder: Path    # the temporary copy

    @property
    def name(self) -> str:
        """The name to show, with the exact commit."""
        short = "the base branch" if self.ref == "refs/grantdiff/base" else self.ref
        return f"{short} ({self.commit[:12]})"

    def path(self, current: Path) -> Path:
        """Where a file from the working tree sits in the earlier copy."""
        try:
            return self.folder / current.resolve().relative_to(self.root)
        except ValueError:
            raise ValueError(f"'{current}' is outside the git repository, so it has no "
                             "earlier version") from None

    def cwd(self) -> Path:
        here = self.path(Path.cwd())
        return here if here.is_dir() else self.folder


@contextmanager
def checkout(ref: str) -> Iterator[Base]:
    """Copy every tracked file at `ref` into a temporary folder.

    A private index keeps the user's staged changes and working tree as they are.
    """
    here = Path.cwd()
    root = Path(git("rev-parse", "--show-toplevel", cwd=here)).resolve()
    try:
        commit = git("rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}",
                     cwd=here)
    except ValueError:
        raise ValueError(f"git has no commit '{ref}'. In CI, fetch the base branch first") from None
    with tempfile.TemporaryDirectory(prefix="grantdiff-", ignore_cleanup_errors=True) as temp:
        folder = Path(temp).resolve() / "base"
        folder.mkdir()
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(temp) / "index")}
        git("read-tree", commit, cwd=root, env=env)
        git("checkout-index", "--all", f"--prefix={folder.as_posix()}/", cwd=root, env=env)
        yield Base(ref, commit, root, folder)
