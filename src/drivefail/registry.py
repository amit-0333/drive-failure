import json
import shutil
from pathlib import Path

from drivefail.config import load_config

REGISTRY = load_config().export_dir.parent / "registry"


def history(root: Path) -> list[str]:
    path = root / "history.json"
    return json.loads(path.read_text()) if path.exists() else []


def register(source: Path, root: Path) -> str:
    version = f"v{len(list(root.glob('v*'))) + 1}"
    (root / version).mkdir(parents=True)
    for name in ("model.txt", "metadata.json"):
        shutil.copy(source / name, root / version / name)
    return version


def promote(version: str, root: Path) -> None:
    (root / "history.json").write_text(json.dumps(history(root) + [version]))


def rollback(root: Path) -> str:
    past = history(root)
    if len(past) < 2:
        raise ValueError("No earlier model to roll back to")
    (root / "history.json").write_text(json.dumps(past[:-1]))
    return past[-2]


def current_dir(root: Path, fallback: Path) -> Path:
    past = history(root)
    return root / past[-1] if past else fallback