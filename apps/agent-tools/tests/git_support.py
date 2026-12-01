"""Disposable Git repositories for committed-change and old-content integration tests.

Only fixtures mutate these repositories; assertions exercise read-only production
operations without an operator checkout, model, remote, or policy substitute.
"""

import os
from pathlib import Path
import subprocess


class Repository:
    def __init__(self, root: Path, object_format="sha1"):
        self.root = root
        root.mkdir()
        self.git("init", "-q", "-b", "main", f"--object-format={object_format}")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")

    def git(self, *args, data=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["git", "--no-optional-locks", "-C", str(self.root), *args],
                              input=data, capture_output=True, check=True, env=env).stdout

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def commit(self, message="fixture"):
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-qm", message)
        return self.git("rev-parse", "HEAD").decode().strip()

    def request(self, baseline, target, **extra):
        return dict(repository_path=self.root, repository="repo:fixture", baseline=baseline, target=target, **extra)

    def snapshot(self):
        """Include Git metadata, index, source bytes and links to detect mutations."""
        return {p.relative_to(self.root).as_posix():
                ("link", os.readlink(p)) if p.is_symlink() else ("file", p.read_bytes())
                for p in self.root.rglob("*") if p.is_symlink() or p.is_file()}
