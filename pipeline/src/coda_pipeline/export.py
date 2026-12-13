"""Export des signes validés vers le site : web/public/signes/<GLOSE>.json + index.json.

Format (SPEC § 5) : coordonnées dans le repère des épaules (origine au milieu des
épaules, unité = largeur d'épaules, y vers le bas), arrondies pour alléger les fichiers.
Une main absente vaut null, jamais des zéros.

On n'exporte que ce que le lecteur dessinera : le haut du corps (le bas est hors champ
dans la plupart des vidéos) et, pour le visage, sourcils, yeux et bouche (SPEC § 5),
qui portent l'expression ; les 478 points du maillage complet alourdiraient tout.
Seuls les signes marqués « bon » par Royston sont exportés.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from coda_pipeline.clean import DEFAULT_CLEAN_DIR, CleanSign, load_clean
from coda_pipeline.download import REPO_ROOT
from coda_pipeline.settings import DEFAULT_SETTINGS, load_settings
from coda_pipeline.vocabulary import DEFAULT_VOCABULARY, VocabularyRow, load_vocabulary

DEFAULT_OUT_DIR = REPO_ROOT / "web" / "public" / "signes"
DEFAULT_VERIFICATION = REPO_ROOT / "data" / "verification.csv"
JAUVERT_LICENCE = "CC BY — Laura Jauvert (découpage parlr/lsf-data, MIT)"

# Points du squelette MediaPipe gardés (indice, nom), dans l'ordre des fichiers exportés.
POSE_POINTS = [
    (0, "nez"),
    (11, "epaule_gauche"),
    (12, "epaule_droite"),
    (13, "coude_gauche"),
    (14, "coude_droit"),
    (15, "poignet_gauche"),
    (16, "poignet_droit"),
    (23, "hanche_gauche"),
    (24, "hanche_droite"),
]

# Contours du maillage du visage MediaPipe (indices officiels du « face mesh »).
FACE_REGIONS = {
    "levres": [61, 146, 91, 181, 84, 17, 314, 405, 321, 375,
               291, 409, 270, 269, 267, 0, 37, 39, 40, 185],
    "oeil_gauche": [263, 249, 390, 373, 374, 380, 381, 382,
                    362, 398, 384, 385, 386, 387, 388, 466],
    "oeil_droit": [33, 7, 163, 144, 145, 153, 154, 155,
                   133, 173, 157, 158, 159, 160, 161, 246],
    "sourcil_gauche": [276, 283, 282, 295, 285, 300, 293, 334, 296, 336],
    "sourcil_droit": [46, 53, 52, 65, 55, 70, 63, 105, 66, 107],
}  # fmt: skip
FACE_POINTS = [index for indices in FACE_REGIONS.values() for index in indices]


@dataclass(frozen=True)
class SignMeta:
    glose: str
    mot: str
    categorie: str
    signeur: str
    source: str
    licence: str


def metas_from_vocabulary(rows: list[VocabularyRow]) -> list[SignMeta]:
    return [
        SignMeta(r.glose, r.mot, r.categorie, r.signeur, r.fichier, JAUVERT_LICENCE) for r in rows
    ]


def _points(points: np.ndarray, decimals: int) -> list[list[float]] | None:
    if np.isnan(points).any():
        return None
    return [[round(float(x), decimals), round(float(y), decimals)] for x, y in points]


def to_frames(sign: CleanSign, decimals: int) -> list[dict]:
    pose_indices = [index for index, _ in POSE_POINTS]
    return [
        {
            "pose": _points(sign.pose[t, pose_indices], decimals),
            "left": _points(sign.left[t], decimals),
            "right": _points(sign.right[t], decimals),
            "face": _points(sign.face[t, FACE_POINTS], decimals),
        }
        for t in range(sign.frames)
    ]


def read_verification(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as f:
        return {row["glose"]: row["statut"] for row in csv.DictReader(f)}


def export_signs(
    metas: list[SignMeta],
    statuses: dict[str, str],
    clean_dir: Path,
    out_dir: Path,
    decimals: int,
) -> list[str]:
    """Écrit les signes « bon » et l'index ; retire les fichiers des signes qui ne le sont plus."""
    out_dir.mkdir(parents=True, exist_ok=True)
    exported, index_entries = [], []
    for meta in metas:
        if statuses.get(meta.glose) != "bon":
            continue
        sign = load_clean(clean_dir / f"{meta.glose}.npz")
        document = {
            "glose": meta.glose,
            "mot": meta.mot,
            "signeur": meta.signeur,
            "source": meta.source,
            "licence": meta.licence,
            "fps": sign.fps,
            "frames": to_frames(sign, decimals),
        }
        # separators sans espaces : fichiers plus légers à télécharger.
        (out_dir / f"{meta.glose}.json").write_text(
            json.dumps(document, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        exported.append(meta.glose)
        index_entries.append(
            {"glose": meta.glose, "mot": meta.mot, "categorie": meta.categorie,
             "images": sign.frames}
        )  # fmt: skip

    # Un signe repassé « à refaire » ne doit pas rester en ligne par oubli.
    keep = {f"{glose}.json" for glose in exported} | {"index.json"}
    for path in out_dir.glob("*.json"):
        if path.name not in keep:
            path.unlink()

    index = {
        "repere": "origine = milieu des épaules, unité = largeur d'épaules, y vers le bas",
        "pose_points": [name for _, name in POSE_POINTS],
        "face_regions": {
            name: [FACE_POINTS.index(i) for i in indices] for name, indices in FACE_REGIONS.items()
        },
        "signes": index_entries,
    }
    (out_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return exported


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporte les signes validés pour le site.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--verification", type=Path, default=DEFAULT_VERIFICATION)
    parser.add_argument("--clean-dir", type=Path, default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    metas = metas_from_vocabulary(load_vocabulary(args.vocabulary))
    statuses = read_verification(args.verification)
    decimals = load_settings(args.settings)["export"]["decimals"]
    exported = export_signs(metas, statuses, args.clean_dir, args.out_dir, decimals)
    size_kb = sum(p.stat().st_size for p in args.out_dir.glob("*.json")) / 1024
    pending = [m.glose for m in metas if m.glose not in statuses]
    print(f"{len(exported)} signe(s) exporté(s) -> {args.out_dir} ({math.ceil(size_kb)} Ko)")
    if pending:
        print(f"{len(pending)} signe(s) pas encore vérifié(s)")


if __name__ == "__main__":
    main()
