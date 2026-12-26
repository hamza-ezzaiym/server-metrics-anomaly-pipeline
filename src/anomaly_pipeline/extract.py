"""Extract : téléchargement des CSV et des annotations, avec cache et reprises."""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import DATA_DIR, LABELS_PATH, NAB_URL


def fetch(path: str, retries: int = 3) -> Path:
    target = DATA_DIR / "raw" / path
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(f"{NAB_URL}/{path}", timeout=30) as response:
                content = response.read()
            break
        except urllib.error.URLError:
            if attempt == retries:
                raise
            time.sleep(2**attempt)
    # Écriture puis renommage : une coupure ne laisse pas de fichier tronqué dans le cache.
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(target)
    return target


def fetch_series(name: str) -> Path:
    return fetch(f"data/realAWSCloudwatch/{name}.csv")


def fetch_incidents(name: str) -> list[tuple[str, str]]:
    labels = json.loads(fetch(LABELS_PATH).read_text())
    return [tuple(window) for window in labels[f"realAWSCloudwatch/{name}.csv"]]
