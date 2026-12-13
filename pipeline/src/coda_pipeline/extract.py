"""Extraction des points clés (corps, mains, visage) avec MediaPipe Tasks.

Pour chaque vidéo, on obtient image par image :
- pose : 33 points du corps (x, y, z, visibilité) ;
- left / right : 21 points par main ;
- face : 478 points du visage.
Résultat dans data/poses_raw/<GLOSE>.npz (non commité, régénérable).

Choix (mesurés le 2026-12-13, ADR 004) :
- Chaque image est d'abord remise à sa taille d'affichage : les vidéos jauvert ont des
  pixels non carrés, MediaPipe verrait sinon une signeuse écrasée en largeur.
- Coordonnées en pixels de cette image : x et y ont la même unité, les distances sont
  justes (en coordonnées 0-1, une unité en x ne vaut pas une unité en y).
- Corps et mains en mode « vidéo » (suivi d'une image à l'autre) : nettement plus de
  mains trouvées qu'en mode « image ».
- « left » et « right » = mains gauche et droite de la signeuse (comme le squelette
  MediaPipe), pas de l'image. Chaque main est rattachée au poignet le plus proche du
  squelette, et rejetée s'il est trop loin (fausse main, SPEC § 6.1).
- Visage cherché sur un recadrage agrandi de la tête (SPEC § 11).
- Une donnée absente vaut NaN, jamais 0 (un 0 serait pris pour une vraie position).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from coda_pipeline.download import REPO_ROOT
from coda_pipeline.models import DEFAULT_MODELS_DIR, MODELS
from coda_pipeline.settings import DEFAULT_SETTINGS, load_settings
from coda_pipeline.videos import DEFAULT_RAW_DIR, probe_video, raw_video_path
from coda_pipeline.vocabulary import DEFAULT_VOCABULARY, load_vocabulary

DEFAULT_OUT_DIR = REPO_ROOT / "data" / "poses_raw"
DEFAULT_REPORT = REPO_ROOT / "reports" / "extraction.json"
ALPHABET_VIDEO = DEFAULT_RAW_DIR / "alphabet" / "alphabet_chiffres.mp4"
ALPHABET_SOURCE = "https://www.youtube.com/watch?v=sK3NyDGAO48"
# Vidéo entière de l'alphabet : elle sera découpée en lettres et chiffres ensuite.
ALPHABET_NAME = "SOURCE-ALPHABET"

# Indices des points du squelette MediaPipe (33 points).
NOSE, LEFT_EAR, RIGHT_EAR = 0, 7, 8
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_WRIST, RIGHT_WRIST = 15, 16


@dataclass
class RawPoses:
    fps: float
    width: int  # taille de l'image analysée (taille d'affichage, pixels carrés)
    height: int
    source: str  # vidéo d'origine (chemin lsf-data ou URL)
    pose: np.ndarray  # (images, 33, 4) : x, y en pixels, z, visibilité
    left: np.ndarray  # (images, 21, 3) : x, y en pixels, z
    right: np.ndarray  # (images, 21, 3)
    face: np.ndarray  # (images, 478, 3)

    @property
    def frames(self) -> int:
        return len(self.pose)


def save_raw(raw: RawPoses, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        fps=raw.fps,
        width=raw.width,
        height=raw.height,
        source=np.array(raw.source),
        pose=raw.pose,
        left=raw.left,
        right=raw.right,
        face=raw.face,
    )


def load_raw(path: Path) -> RawPoses:
    with np.load(path) as data:
        return RawPoses(
            fps=float(data["fps"]),
            width=int(data["width"]),
            height=int(data["height"]),
            source=str(data["source"]),
            pose=data["pose"],
            left=data["left"],
            right=data["right"],
            face=data["face"],
        )


def assign_hands(
    hand_wrists: list[np.ndarray],
    left_wrist: np.ndarray,
    right_wrist: np.ndarray,
    max_dist: float,
) -> dict[str, int | None]:
    """Associe chaque main détectée au poignet du squelette le plus proche.

    On ne se fie pas à l'étiquette gauche/droite de MediaPipe : elle se trompe souvent
    quand les mains se croisent ou quand une seule est visible. La position du poignet
    du squelette est bien plus fiable. On attribue d'abord les couples les plus proches ;
    une main trop loin de tout poignet est une fausse main et n'est pas gardée.
    """
    wrists = {"left": left_wrist, "right": right_wrist}
    pairs = []
    for i, hand in enumerate(hand_wrists):
        for side, wrist in wrists.items():
            dist = float(np.linalg.norm(hand[:2] - wrist[:2]))
            if not math.isnan(dist) and dist <= max_dist:
                pairs.append((dist, i, side))

    result: dict[str, int | None] = {"left": None, "right": None}
    used: set[int] = set()
    for _, i, side in sorted(pairs):
        if result[side] is None and i not in used:
            result[side] = i
            used.add(i)
    return result


def head_box(
    nose: np.ndarray, ear_distance: float, scale: float, size: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Carré autour du nez (x0, y0, x1, y1), coupé aux bords de l'image."""
    half = ear_distance * scale / 2
    width, height = size
    return (
        max(0, round(nose[0] - half)),
        max(0, round(nose[1] - half)),
        min(width, round(nose[0] + half)),
        min(height, round(nose[1] + half)),
    )


def crop_to_frame(points: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """Ramène des points (0-1 dans le recadrage) en pixels de l'image entière."""
    x0, y0, x1, y1 = box
    mapped = points.astype(np.float64).copy()
    mapped[:, 0] = x0 + points[:, 0] * (x1 - x0)
    mapped[:, 1] = y0 + points[:, 1] * (y1 - y0)
    return mapped


class Extractor:
    """Fait tourner les trois modèles MediaPipe sur une vidéo."""

    def __init__(
        self,
        models_dir: Path = DEFAULT_MODELS_DIR,
        hand_confidence: float = 0.5,
        max_wrist_distance: float = 0.5,
        face_crop_scale: float = 3.0,
        face_crop_size: int = 256,
        recover_confidence: float = 0.3,
        recover_crop_scale: float = 1.5,
    ):
        self.models_dir = models_dir
        self.hand_confidence = hand_confidence
        self.max_wrist_distance = max_wrist_distance
        self.face_crop_scale = face_crop_scale
        self.face_crop_size = face_crop_size
        self.recover_confidence = recover_confidence
        self.recover_crop_scale = recover_crop_scale
        self._face = None
        self._hand_crop = None

    def __enter__(self) -> Extractor:
        from mediapipe.tasks.python import BaseOptions, vision

        # Visage en mode « image » : le recadrage change à chaque image, le suivi d'une
        # image à l'autre n'aurait pas de sens.
        self._face = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model("face"))),
                running_mode=vision.RunningMode.IMAGE,
                num_faces=1,
            )
        )
        # Seconde passe pour les mains manquées (mode « image », recadrage autour du poignet).
        self._hand_crop = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model("hand"))),
                running_mode=vision.RunningMode.IMAGE,
                num_hands=2,
                min_hand_detection_confidence=self.recover_confidence,
                min_hand_presence_confidence=self.recover_confidence,
            )
        )
        return self

    def __exit__(self, *exc) -> None:
        for model in (self._face, self._hand_crop):
            if model is not None:
                model.close()

    def _model(self, name: str) -> Path:
        return self.models_dir / MODELS[name].filename

    def _video_landmarkers(self):
        # Mode « vidéo » : un détecteur neuf par vidéo, car il garde la mémoire des
        # images précédentes et exige des temps toujours croissants.
        from mediapipe.tasks.python import BaseOptions, vision

        pose = vision.PoseLandmarker.create_from_options(
            vision.PoseLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model("pose"))),
                running_mode=vision.RunningMode.VIDEO,
            )
        )
        hands = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model("hand"))),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=self.hand_confidence,
                min_hand_presence_confidence=self.hand_confidence,
                min_tracking_confidence=self.hand_confidence,
            )
        )
        return pose, hands

    def _detect_face(self, rgb: np.ndarray, pose_xy: np.ndarray) -> np.ndarray | None:
        import cv2
        import mediapipe as mp

        height, width = rgb.shape[:2]
        ear_distance = float(np.linalg.norm(pose_xy[LEFT_EAR] - pose_xy[RIGHT_EAR]))
        if math.isnan(ear_distance) or ear_distance < 1:
            return None
        box = head_box(pose_xy[NOSE], ear_distance, self.face_crop_scale, (width, height))
        x0, y0, x1, y1 = box
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        crop = rgb[y0:y1, x0:x1]
        # Agrandissement uniforme (même facteur en x et en y) : pas de déformation.
        factor = self.face_crop_size / max(crop.shape[:2])
        crop = cv2.resize(crop, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop))
        result = self._face.detect(image)
        if not result.face_landmarks:
            return None
        points = np.array([(p.x, p.y, p.z) for p in result.face_landmarks[0]])
        return crop_to_frame(points, box)

    def _recover_hand(
        self, rgb: np.ndarray, wrist: np.ndarray, shoulder_width: float
    ) -> np.ndarray | None:
        """Cherche une main manquée dans un carré agrandi autour du poignet du squelette.

        Sur nos vidéos (480p, flou de mouvement), la main ne fait qu'une quarantaine de
        pixels et MediaPipe la rate souvent sur l'image entière. Le squelette, lui, trouve
        toujours le poignet : on zoome là. Mesuré le 2026-12-13 sur 6 signes : 47 des 81
        mains manquées (poignet levé) retrouvées (ADR 004).
        """
        import cv2
        import mediapipe as mp

        if math.isnan(wrist[0]) or math.isnan(shoulder_width):
            return None
        height, width = rgb.shape[:2]
        box = head_box(wrist, shoulder_width, self.recover_crop_scale, (width, height))
        x0, y0, x1, y1 = box
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None  # poignet hors de l'image
        crop = rgb[y0:y1, x0:x1]
        factor = self.face_crop_size / max(crop.shape[:2])
        crop = cv2.resize(crop, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
        result = self._hand_crop.detect(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop))
        )
        hands = [
            crop_to_frame(np.array([(p.x, p.y, p.z) for p in hand]), box)
            for hand in result.hand_landmarks
        ]
        # Même règle que la première passe : la main doit être près de CE poignet.
        nowhere = np.array([math.nan, math.nan])
        chosen = assign_hands(
            [h[0] for h in hands], wrist, nowhere, self.max_wrist_distance * shoulder_width
        )["left"]
        return None if chosen is None else hands[chosen]

    def extract(self, video_path: Path, source: str) -> RawPoses:
        import cv2
        import mediapipe as mp

        info = probe_video(video_path)
        width, height = info.display_width, info.height
        n = info.frames
        pose = np.full((n, 33, 4), np.nan, dtype=np.float32)
        left = np.full((n, 21, 3), np.nan, dtype=np.float32)
        right = np.full((n, 21, 3), np.nan, dtype=np.float32)
        face = np.full((n, 478, 3), np.nan, dtype=np.float32)

        pose_model, hand_model = self._video_landmarkers()
        capture = cv2.VideoCapture(str(video_path))
        try:
            for t in range(n):
                ok, frame = capture.read()
                if not ok:
                    raise ValueError(f"{video_path.name} : lecture interrompue à l'image {t}")
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_CUBIC)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                timestamp_ms = round(t * 1000 / info.fps)

                pose_result = pose_model.detect_for_video(image, timestamp_ms)
                hand_result = hand_model.detect_for_video(image, timestamp_ms)
                if not pose_result.pose_landmarks:
                    continue  # sans squelette, rien n'est vérifiable : l'image reste vide
                pose[t] = [
                    (p.x * width, p.y * height, p.z, p.visibility)
                    for p in pose_result.pose_landmarks[0]
                ]
                pose_xy = pose[t, :, :2]

                hands = [
                    np.array([(p.x * width, p.y * height, p.z) for p in hand])
                    for hand in hand_result.hand_landmarks
                ]
                shoulder_width = float(
                    np.linalg.norm(pose_xy[LEFT_SHOULDER] - pose_xy[RIGHT_SHOULDER])
                )
                sides = assign_hands(
                    [h[0] for h in hands],  # point 0 d'une main = poignet
                    pose_xy[LEFT_WRIST],
                    pose_xy[RIGHT_WRIST],
                    self.max_wrist_distance * shoulder_width,
                )
                for side, wrist_index, track in (
                    ("left", LEFT_WRIST, left),
                    ("right", RIGHT_WRIST, right),
                ):
                    if sides[side] is not None:
                        track[t] = hands[sides[side]]
                    else:
                        found = self._recover_hand(rgb, pose_xy[wrist_index], shoulder_width)
                        if found is not None:
                            track[t] = found

                face_points = self._detect_face(rgb, pose_xy)
                if face_points is not None:
                    face[t] = face_points
        finally:
            capture.release()
            pose_model.close()
            hand_model.close()

        return RawPoses(info.fps, width, height, source, pose, left, right, face)


def detection_rates(raw: RawPoses) -> dict:
    """Part des images où chaque élément a été trouvé (pour le rapport d'extraction)."""

    def found(points: np.ndarray) -> np.ndarray:
        return ~np.isnan(points[:, 0, 0])

    return {
        "frames": raw.frames,
        "pose": round(float(found(raw.pose).mean()), 3),
        "left": round(float(found(raw.left).mean()), 3),
        "right": round(float(found(raw.right).mean()), 3),
        "any_hand": round(float((found(raw.left) | found(raw.right)).mean()), 3),
        "face": round(float(found(raw.face).mean()), 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrait les points clés des vidéos.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS_DIR)
    parser.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--force", action="store_true", help="refait même si déjà extrait")
    parser.add_argument("--only", nargs="*", help="seulement ces gloses")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    jobs = [
        (row.glose, raw_video_path(row, args.raw_dir), row.fichier)
        for row in load_vocabulary(args.vocabulary)
    ]
    alphabet = args.raw_dir / "alphabet" / ALPHABET_VIDEO.name
    if alphabet.exists():
        jobs.append((ALPHABET_NAME, alphabet, ALPHABET_SOURCE))
    if args.only:
        jobs = [job for job in jobs if job[0] in args.only]

    config = load_settings(args.settings)["extract"]
    report = {}
    with Extractor(
        args.models_dir,
        hand_confidence=config["hand_confidence"],
        max_wrist_distance=config["max_wrist_distance"],
        face_crop_scale=config["face_crop_scale"],
        face_crop_size=config["face_crop_size"],
        recover_confidence=config["recover_confidence"],
        recover_crop_scale=config["recover_crop_scale"],
    ) as extractor:
        for i, (name, video, source) in enumerate(jobs, start=1):
            out = args.out_dir / f"{name}.npz"
            # Reprise possible : ce qui est déjà extrait n'est pas refait.
            if out.exists() and not args.force:
                raw = load_raw(out)
            else:
                raw = extractor.extract(video, source)
                save_raw(raw, out)
            report[name] = detection_rates(raw)
            rates = report[name]
            print(
                f"[{i}/{len(jobs)}] {name}: {rates['frames']} images, "
                f"mains {rates['any_hand']:.0%}, visage {rates['face']:.0%}"
            )

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"rapport -> {args.report}")


if __name__ == "__main__":
    main()
