"""Nettoyage des poses brutes : repère commun, découpe du repos, trous courts, lissage.

Chaque étape est volontairement simple et explicable, et aucune n'invente de mouvement :
- découpe : on retire le début et la fin où la signeuse a les bras au repos ;
- trous : une main qui disparaît une ou deux images (flou de mouvement) est
  reconstituée en ligne droite entre l'avant et l'après ; un trou plus long reste vide ;
- lissage : moyenne pondérée 1-2-1 avec les deux images voisines, qui atténue les
  tremblements de MediaPipe sans arrondir le geste (à 14 images/s, un lissage plus
  large effacerait les mouvements rapides).
Résultat dans data/poses_clean/<GLOSE>.npz : points en 2D (x, y), NaN si absent.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np

from coda_pipeline.download import REPO_ROOT
from coda_pipeline.extract import (
    ALPHABET_NAME,
    LEFT_WRIST,
    RIGHT_WRIST,
    RawPoses,
    load_raw,
)
from coda_pipeline.extract import (
    DEFAULT_OUT_DIR as DEFAULT_RAW_POSES_DIR,
)
from coda_pipeline.normalize import normalize_points, shoulder_frame
from coda_pipeline.settings import DEFAULT_SETTINGS, load_settings

DEFAULT_CLEAN_DIR = REPO_ROOT / "data" / "poses_clean"


@dataclass
class CleanSign:
    fps: float
    source: str
    trim: tuple[int, int]  # images gardées dans la vidéo d'origine : [début, fin[
    pose: np.ndarray  # (images, 33, 2)
    left: np.ndarray  # (images, 21, 2)
    right: np.ndarray  # (images, 21, 2)
    face: np.ndarray  # (images, 478, 2)
    # Repère, en pixels de l'image analysée : il permet de redessiner le squelette
    # par-dessus la vidéo (page de vérification). Pixel = origin + point × scale.
    origin: tuple[float, float] = (0.0, 0.0)
    scale: float = 1.0
    image_size: tuple[int, int] = (0, 0)

    @property
    def frames(self) -> int:
        return len(self.pose)


def _valid_frames(points: np.ndarray) -> np.ndarray:
    # Une main (ou le visage) est trouvée entière ou pas du tout : le premier point suffit.
    return ~np.isnan(points[:, 0, 0])


def fill_short_gaps(points: np.ndarray, max_gap: int) -> np.ndarray:
    """Comble en ligne droite les trous d'au plus `max_gap` images entre deux images vues."""
    filled = points.copy()
    valid = np.flatnonzero(_valid_frames(points))
    for before, after in pairwise(valid):
        gap = after - before - 1
        if 0 < gap <= max_gap:
            for t in range(before + 1, after):
                ratio = (t - before) / (after - before)
                filled[t] = (1 - ratio) * points[before] + ratio * points[after]
    return filled


def smooth(points: np.ndarray) -> np.ndarray:
    """Lissage 1-2-1. Une image n'est lissée que si ses deux voisines existent."""
    smoothed = points.copy()
    valid = _valid_frames(points)
    for t in range(1, len(points) - 1):
        if valid[t - 1] and valid[t] and valid[t + 1]:
            smoothed[t] = (points[t - 1] + 2 * points[t] + points[t + 1]) / 4
    return smoothed


def active_range(
    left_wrist_y: np.ndarray, right_wrist_y: np.ndarray, rest_y: float, margin: int
) -> tuple[int, int]:
    """Images où au moins un poignet est levé (y < rest_y), plus une marge de chaque côté.

    On se sert des poignets du squelette, pas des mains : MediaPipe perd souvent la main
    au repos (basse, floue, hors champ), alors que le squelette estime toujours le poignet.
    """
    raised = (left_wrist_y < rest_y) | (right_wrist_y < rest_y)  # NaN < x vaut False
    frames = np.flatnonzero(raised)
    total = len(left_wrist_y)
    if len(frames) == 0:
        return 0, total
    return max(0, frames[0] - margin), min(total, frames[-1] + 1 + margin)


def clean_sign(raw: RawPoses, rest_y: float, margin: int, max_gap: int) -> CleanSign:
    center, width = shoulder_frame(raw.pose[..., :2])
    pose, left, right, face = (
        normalize_points(points[..., :2].astype(np.float64), center, width)
        for points in (raw.pose, raw.left, raw.right, raw.face)
    )
    start, end = active_range(pose[:, LEFT_WRIST, 1], pose[:, RIGHT_WRIST, 1], rest_y, margin)
    pose, left, right, face = (
        smooth(fill_short_gaps(points[start:end], max_gap)) for points in (pose, left, right, face)
    )
    return CleanSign(
        raw.fps,
        raw.source,
        (int(start), int(end)),
        pose,
        left,
        right,
        face,
        origin=(float(center[0]), float(center[1])),
        scale=width,
        image_size=(raw.width, raw.height),
    )


def save_clean(sign: CleanSign, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        fps=sign.fps,
        source=np.array(sign.source),
        trim=np.array(sign.trim),
        pose=sign.pose.astype(np.float32),
        left=sign.left.astype(np.float32),
        right=sign.right.astype(np.float32),
        face=sign.face.astype(np.float32),
        origin=np.array(sign.origin),
        scale=sign.scale,
        image_size=np.array(sign.image_size),
    )


def load_clean(path: Path) -> CleanSign:
    with np.load(path) as data:
        return CleanSign(
            fps=float(data["fps"]),
            source=str(data["source"]),
            trim=(int(data["trim"][0]), int(data["trim"][1])),
            pose=data["pose"],
            left=data["left"],
            right=data["right"],
            face=data["face"],
            origin=(float(data["origin"][0]), float(data["origin"][1])),
            scale=float(data["scale"]),
            image_size=(int(data["image_size"][0]), int(data["image_size"][1])),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Nettoie et normalise les poses brutes.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_POSES_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    config = load_settings(args.settings)["clean"]
    paths = sorted(p for p in args.raw_dir.glob("*.npz") if p.stem != ALPHABET_NAME)
    for path in paths:
        raw = load_raw(path)
        sign = clean_sign(
            raw,
            rest_y=config["rest_y"],
            margin=config["margin_frames"],
            # Trous en secondes dans les réglages : la vidéo de l'alphabet n'a pas la même
            # cadence (25 images/s) que les signes (14 images/s).
            max_gap=max(1, round(config["max_gap_s"] * raw.fps)),
        )
        save_clean(sign, args.out_dir / path.name)
    print(f"{len(paths)} signe(s) nettoyé(s) -> {args.out_dir}")


if __name__ == "__main__":
    main()
