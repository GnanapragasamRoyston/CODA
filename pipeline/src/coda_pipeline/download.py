"""Index des vidéos disponibles dans LSF_data (dépôt GitHub parlr/lsf-data).

Phase A : on ne télécharge pas encore les vidéos, on construit seulement la liste
de ce qui existe (signeur, mot, chemin). Cette liste est commitée dans
data/lsf_data_index.csv pour que la validation du vocabulaire tourne sans réseau
(en CI notamment). Le téléchargement fichier par fichier arrive en phase B.
"""

from __future__ import annotations

import argparse
import csv
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_INDEX = REPO_ROOT / "data" / "lsf_data_index.csv"

# API GitHub plutôt que Hugging Face : HF est parfois bloqué (SPEC § 2.1).
TREE_URL = "https://api.github.com/repos/parlr/lsf-data/git/trees/master?recursive=1"


@dataclass(frozen=True)
class VideoEntry:
    signer: str
    word: str  # nom du fichier sans extension = mot français
    path: str  # chemin dans le dépôt lsf-data, ex. videos/jauvert/bonjour.webm


def parse_tree(tree: dict) -> list[VideoEntry]:
    """Extrait les vidéos `videos/<signeur>/<mot>.webm` d'un arbre Git renvoyé par GitHub."""
    # Un arbre tronqué donnerait un dictionnaire incomplet sans le dire : on refuse.
    if tree.get("truncated"):
        raise ValueError("arbre GitHub tronqué : la liste des vidéos serait incomplète")

    entries = []
    for node in tree.get("tree", []):
        if node.get("type") != "blob":
            continue
        parts = PurePosixPath(node["path"]).parts
        # Exactement videos/<signeur>/<fichier>.webm : on ignore les sous-dossiers éventuels.
        if len(parts) != 3 or parts[0] != "videos" or not parts[2].endswith(".webm"):
            continue
        entries.append(
            VideoEntry(signer=parts[1], word=parts[2][: -len(".webm")], path=node["path"])
        )
    return sorted(entries, key=lambda e: (e.signer, e.word))


def fetch_tree(url: str = TREE_URL) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "coda-pipeline"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def write_index(entries: list[VideoEntry], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["signer", "word", "path"])
        writer.writerows((e.signer, e.word, e.path) for e in entries)


def read_index(path: Path) -> list[VideoEntry]:
    with path.open(encoding="utf-8", newline="") as f:
        return [VideoEntry(r["signer"], r["word"], r["path"]) for r in csv.DictReader(f)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Construit l'index des vidéos LSF_data.")
    parser.add_argument("--out", type=Path, default=DEFAULT_INDEX)
    args = parser.parse_args()

    entries = parse_tree(fetch_tree())
    write_index(entries, args.out)
    by_signer: dict[str, int] = {}
    for e in entries:
        by_signer[e.signer] = by_signer.get(e.signer, 0) + 1
    print(f"{len(entries)} vidéos -> {args.out}")
    for signer, count in sorted(by_signer.items()):
        print(f"  {signer}: {count}")


if __name__ == "__main__":
    main()
