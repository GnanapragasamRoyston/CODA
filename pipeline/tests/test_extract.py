"""Tests de l'extraction : les calculs purs sans MediaPipe, plus un essai réel si possible."""

import math

import numpy as np
import pytest

from coda_pipeline.download import REPO_ROOT
from coda_pipeline.extract import (
    LEFT_SHOULDER,
    RIGHT_SHOULDER,
    RawPoses,
    assign_hands,
    crop_to_frame,
    head_box,
    load_raw,
    save_raw,
)

LEFT_WRIST = np.array([300.0, 300.0])  # poignet gauche de la signeuse (à droite de l'image)
RIGHT_WRIST = np.array([100.0, 300.0])
SHOULDER_WIDTH = 100.0


def test_assign_hands_matches_each_hand_to_nearest_pose_wrist():
    hands = [np.array([105.0, 295.0]), np.array([298.0, 310.0])]
    sides = assign_hands(hands, LEFT_WRIST, RIGHT_WRIST, max_dist=50.0)
    assert sides == {"left": 1, "right": 0}


def test_assign_hands_rejects_hand_far_from_both_wrists():
    # Une « main » détectée sur le tableau derrière la signeuse : rejetée.
    hands = [np.array([600.0, 50.0])]
    assert assign_hands(hands, LEFT_WRIST, RIGHT_WRIST, max_dist=50.0) == {
        "left": None,
        "right": None,
    }


def test_assign_hands_keeps_closest_when_two_hands_compete_for_one_wrist():
    # Deux détections près du même poignet (doublon) : on garde la plus proche,
    # l'autre est trop loin du poignet droit pour lui être donnée.
    hands = [np.array([320.0, 300.0]), np.array([302.0, 301.0])]
    assert assign_hands(hands, LEFT_WRIST, RIGHT_WRIST, max_dist=50.0) == {
        "left": 1,
        "right": None,
    }


def test_assign_hands_without_pose_keeps_nothing():
    # Sans squelette, impossible de vérifier qu'une main est vraie : on ne garde rien.
    nan = np.array([math.nan, math.nan])
    hands = [np.array([105.0, 295.0])]
    assert assign_hands(hands, nan, nan, max_dist=50.0) == {"left": None, "right": None}


def test_head_box_is_square_centered_on_nose_and_clipped():
    box = head_box(nose=np.array([400.0, 100.0]), ear_distance=40.0, scale=3.0, size=(853, 480))
    assert box == (340, 40, 460, 160)
    clipped = head_box(nose=np.array([20.0, 20.0]), ear_distance=40.0, scale=3.0, size=(853, 480))
    assert clipped == (0, 0, 80, 80)


def test_crop_to_frame_maps_normalized_crop_points_back_to_pixels():
    points = np.array([[0.0, 0.0, 0.1], [0.5, 1.0, 0.2]])
    mapped = crop_to_frame(points, box=(340, 40, 460, 160))
    np.testing.assert_allclose(mapped, [[340.0, 40.0, 0.1], [400.0, 160.0, 0.2]])


def make_raw(frames=3):
    nan_hand = np.full((frames, 21, 3), np.nan, dtype=np.float32)
    return RawPoses(
        fps=14.0,
        width=853,
        height=480,
        source="videos/jauvert/bonjour.webm",
        pose=np.zeros((frames, 33, 4), dtype=np.float32),
        left=nan_hand,
        right=np.ones((frames, 21, 3), dtype=np.float32),
        face=np.full((frames, 478, 3), np.nan, dtype=np.float32),
    )


def test_raw_poses_round_trip(tmp_path):
    raw = make_raw()
    path = tmp_path / "BONJOUR.npz"
    save_raw(raw, path)
    loaded = load_raw(path)
    assert (loaded.fps, loaded.width, loaded.height, loaded.source) == (
        14.0,
        853,
        480,
        "videos/jauvert/bonjour.webm",
    )
    np.testing.assert_array_equal(loaded.right, raw.right)
    assert np.isnan(loaded.left).all()  # main absente = NaN, jamais des zéros
    assert loaded.frames == 3


REAL_VIDEO = REPO_ROOT / "data" / "raw" / "jauvert" / "BONJOUR.webm"
MODELS_DIR = REPO_ROOT / "pipeline" / "models"


@pytest.mark.skipif(
    not REAL_VIDEO.exists() or not (MODELS_DIR / "hand_landmarker.task").exists(),
    reason="vidéo ou modèles absents (make videos, make setup)",
)
def test_extract_video_on_real_sign():
    pytest.importorskip("mediapipe")
    from coda_pipeline.extract import Extractor

    with Extractor(MODELS_DIR) as extractor:
        raw = extractor.extract(REAL_VIDEO, source="videos/jauvert/bonjour.webm")

    assert (raw.width, raw.height, raw.fps) == (853, 480, 14.0)
    assert raw.pose.shape == (35, 33, 4)
    assert raw.left.shape == raw.right.shape == (35, 21, 3)
    assert raw.face.shape == (35, 478, 3)
    # Le squelette est trouvé sur toutes les images, et au moins une main sur la plupart.
    assert not np.isnan(raw.pose[:, 0, 0]).any()
    has_hand = ~np.isnan(raw.left[:, 0, 0]) | ~np.isnan(raw.right[:, 0, 0])
    assert has_hand.mean() > 0.8


TRAVAILLER = REPO_ROOT / "data" / "raw" / "jauvert" / "TRAVAILLER.webm"


@pytest.mark.skipif(
    not TRAVAILLER.exists() or not (MODELS_DIR / "hand_landmarker.task").exists(),
    reason="vidéo ou modèles absents (make videos, make setup)",
)
def test_raised_hands_are_found_thanks_to_wrist_crop():
    # TRAVAILLER : deux mains levées et floues, la première passe en ratait 22 images sur 33.
    pytest.importorskip("mediapipe")
    from coda_pipeline.extract import Extractor

    with Extractor(MODELS_DIR) as extractor:
        raw = extractor.extract(TRAVAILLER, source="videos/jauvert/travailler.webm")

    shoulders_y = (raw.pose[:, LEFT_SHOULDER, 1] + raw.pose[:, RIGHT_SHOULDER, 1]) / 2
    width = np.linalg.norm(raw.pose[:, LEFT_SHOULDER, :2] - raw.pose[:, RIGHT_SHOULDER, :2], axis=1)
    from coda_pipeline.extract import LEFT_WRIST as LEFT
    from coda_pipeline.extract import RIGHT_WRIST as RIGHT

    for wrist, hand in ((LEFT, raw.left), (RIGHT, raw.right)):
        raised = (raw.pose[:, wrist, 1] - shoulders_y) / width < 1.2
        found = ~np.isnan(hand[raised, 0, 0])
        assert found.mean() >= 0.85
