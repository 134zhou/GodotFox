"""Run the published file set in a fresh Git clone with no sibling assets."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

from harness import ROOT, engine_path


def git(directory, *args):
    return subprocess.check_output(["git", *args], cwd=directory)


def clone_project(workspace):
    seed = workspace / "snapshot"
    clone = workspace / "clean checkout"
    names = git(ROOT, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for entry in names.split(b"\0"):
        if not entry:
            continue
        source = ROOT / entry.decode("utf8")
        if source.is_file():
            target = seed / source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    git(seed, "init", "-q", "-b", "main")
    git(seed, "-c", "core.safecrlf=false", "add", "-f", ".")
    git(seed, "-c", "user.name=Local validation", "-c", "user.email=test@example.invalid",
        "commit", "--no-gpg-sign", "-qm", "Local validation snapshot")
    git(workspace, "clone", "--no-local", "-q", str(seed), str(clone))
    return clone


def main():
    engine = str(engine_path().resolve())
    with TemporaryDirectory(prefix="fox relocation ") as directory:
        clone = clone_project(Path(directory))
        subprocess.run([engine, "--headless", "--path", ".", "--import"], cwd=clone, check=True)
        for suite in ("body", "wardrobe", "face", "jiuhu", "fit", "fit_motion", "head", "ear_seam", "mcp"):
            subprocess.run([sys.executable, f"tools/verify_{suite}.py"], cwd=clone,
                           env=dict(os.environ, GODOT_BIN=engine, PYTHONUTF8="1"), check=True)
        status = git(clone, "status", "--porcelain")
        assert not status, status.decode("utf8")
        shutil.copytree(clone / "checks", ROOT / "checks" / "relocation", dirs_exist_ok=True)
    print("Fresh clone, renderer suites and clean Git status passed.")


if __name__ == "__main__":
    main()

