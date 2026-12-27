"""Fingerprint inputs and publish run folders so that a failed run leaves nothing behind."""

import hashlib
import json
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

PACKAGE = Path(__file__).parent


def fingerprint(path: Path) -> str:
    """Return the SHA-256 of a file."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_fingerprints(*folders: str) -> dict[str, str]:
    """Hash the modules in the named `recsys` folders, to record which code made a run."""
    paths = sorted(path for folder in folders for path in (PACKAGE / folder).rglob("*.py"))
    return {path.relative_to(PACKAGE).as_posix(): fingerprint(path) for path in paths}


def source_revision() -> dict[str, str | bool] | None:
    """Return the Git commit of this code and whether it had uncommitted edits, or None outside a checkout."""
    def git(*command: str) -> str:
        return subprocess.run(("git", "-C", str(PACKAGE), *command), capture_output=True, text=True, check=True).stdout

    try:
        if not git("ls-files", "__init__.py"):
            return None  # Installed inside some other project's checkout.
        return {"commit": git("rev-parse", "HEAD").strip(),
                "uncommitted_changes": bool(git("status", "--porcelain", "."))}
    except (OSError, subprocess.CalledProcessError):
        return None


class InputFiles:
    """The files a run reads, with their hashes at the start of the run."""

    def __init__(self, paths: Mapping[str, Path]) -> None:
        self._paths = dict(paths)
        self.record = {name: {"file": path.name, "sha256": fingerprint(path)} for name, path in paths.items()}

    def check_unchanged(self) -> None:
        for name, path in self._paths.items():
            if fingerprint(path) != self.record[name]["sha256"]:
                raise ValueError(f"{path.name} changed while the run was in progress.")


def require_new(output_dir: Path) -> None:
    """Refuse to reuse a run folder. Call this before slow work as well as when publishing."""
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")


@contextmanager
def publish_directory(output_dir: Path) -> Iterator[Path]:
    """Yield a temporary folder that becomes `output_dir` only if the block succeeds."""
    require_new(output_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{output_dir.name}-", dir=output_dir.parent) as temporary:
        pending = Path(temporary) / "ready"
        pending.mkdir()
        yield pending
        pending.rename(output_dir)


def write_json(path: Path, content: dict) -> None:
    path.write_text(json.dumps(content, indent=2, allow_nan=False) + "\n", encoding="utf-8")
