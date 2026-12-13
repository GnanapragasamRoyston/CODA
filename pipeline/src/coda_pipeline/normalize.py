"""Normalisation : un repère commun à tous les signes, quel que soit le cadrage.

Les vidéos viennent de plusieurs tournages (plan large, plan serré) : la signeuse n'a
ni la même taille ni la même place à l'image. On exprime donc chaque point dans un
repère lié à son corps (SPEC § 5) :
- origine = milieu des épaules ;
- unité = largeur d'épaules ;
- x vers la droite de l'image, y vers le bas (comme un canvas de navigateur).

Le repère est calculé une fois par signe (médiane sur toutes les images), pas image par
image : sinon le buste deviendrait immobile et on effacerait les vrais mouvements du
corps. La médiane ignore les quelques images où une épaule serait mal placée.
"""

from __future__ import annotations

import numpy as np

LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12


def shoulder_frame(pose_xy: np.ndarray) -> tuple[np.ndarray, float]:
    """Centre et largeur des épaules (médianes sur les images), en pixels."""
    left = pose_xy[:, LEFT_SHOULDER]
    right = pose_xy[:, RIGHT_SHOULDER]
    valid = ~np.isnan(left[:, 0]) & ~np.isnan(right[:, 0])
    if not valid.any():
        raise ValueError("aucune image avec les deux épaules : impossible de normaliser")
    center = np.median((left[valid] + right[valid]) / 2, axis=0)
    width = float(np.median(np.linalg.norm(left[valid] - right[valid], axis=1)))
    return center, width


def normalize_points(points: np.ndarray, center: np.ndarray, width: float) -> np.ndarray:
    """(images, points, 2) en pixels -> même forme dans le repère des épaules."""
    return (points - center) / width
