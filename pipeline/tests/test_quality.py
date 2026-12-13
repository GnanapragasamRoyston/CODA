"""Tests du score qualité des signes."""

import numpy as np
import pytest

from coda_pipeline.clean import CleanSign
from coda_pipeline.extract import LEFT_WRIST, RIGHT_WRIST
from coda_pipeline.quality import Thresholds, alerts, sign_metrics, sort_for_review

NAN = np.nan
THRESHOLDS = Thresholds(
    max_missing_hand_ratio=0.2,
    max_hand_speed=10.0,
    min_duration_s=0.5,
    max_duration_s=5.0,
    max_missing_face_ratio=0.5,
)


def make_sign(frames=10, fps=10.0):
    pose = np.zeros((frames, 33, 2))
    right = np.zeros((frames, 21, 2))
    right[:, :, 0] = np.linspace(0, 0.9, frames)[:, None]  # main droite : 1 unité/s
    pose[:, RIGHT_WRIST] = right[:, 0]
    return CleanSign(
        fps=fps,
        source="x",
        trim=(0, frames),
        pose=pose,
        left=np.full((frames, 21, 2), NAN),  # main gauche au repos, jamais vue
        right=right,
        face=np.zeros((frames, 478, 2)),
    )


def test_sign_metrics_on_clean_one_handed_sign():
    metrics = sign_metrics(make_sign())
    assert metrics["duration_s"] == pytest.approx(1.0)
    # Main gauche absente tout le temps, mais c'est la main la mieux suivie qui compte.
    assert metrics["missing_hand_ratio"] == 0.0
    assert metrics["max_hand_speed"] == pytest.approx(1.0)
    assert metrics["missing_face_ratio"] == 0.0
    assert alerts(metrics, THRESHOLDS) == []


def test_jump_in_hand_track_is_flagged():
    sign = make_sign()
    sign.right[5, 0] = [3.0, 0.0]  # saut de ~2,5 largeurs d'épaules en 0,1 s : erreur
    metrics = sign_metrics(sign)
    assert metrics["max_hand_speed"] > 10.0
    assert any("saut" in a for a in alerts(metrics, THRESHOLDS))


def test_missing_hand_and_face_are_flagged():
    sign = make_sign()
    sign.right[:4] = NAN
    sign.face[:8] = NAN
    found = alerts(sign_metrics(sign), THRESHOLDS)
    assert any("main absente 40 %" in a for a in found)
    assert any("visage absent 80 %" in a for a in found)


def test_duration_out_of_bounds_is_flagged():
    assert any("court" in a for a in alerts(sign_metrics(make_sign(frames=3)), THRESHOLDS))
    long_sign = make_sign(frames=60)
    assert any("long" in a for a in alerts(sign_metrics(long_sign), THRESHOLDS))


def test_wrist_speed_ignores_frames_next_to_missing_hand():
    sign = make_sign()
    sign.right[3] = NAN  # pas de vitesse calculable autour d'un trou : pas de faux saut
    assert sign_metrics(sign)["max_hand_speed"] == pytest.approx(1.0)


def test_sign_without_any_hand_is_fully_missing_and_flagged():
    sign = make_sign()
    sign.left[:] = NAN
    sign.right[:] = NAN
    sign.pose[:, LEFT_WRIST] = 0.0
    metrics = sign_metrics(sign)
    assert metrics["missing_hand_ratio"] == 1.0
    assert metrics["max_hand_speed"] == 0.0
    assert any("main absente 100 %" in a for a in alerts(metrics, THRESHOLDS))


def test_sort_for_review_puts_most_alerts_first_then_missing_hands():
    report = {
        "OK": {"alerts": [], "metrics": {"missing_hand_ratio": 0.0}},
        "UNE": {"alerts": ["a"], "metrics": {"missing_hand_ratio": 0.1}},
        "DEUX": {"alerts": ["a", "b"], "metrics": {"missing_hand_ratio": 0.0}},
        "UNE-PIRE": {"alerts": ["a"], "metrics": {"missing_hand_ratio": 0.5}},
    }
    assert sort_for_review(report) == ["DEUX", "UNE-PIRE", "UNE", "OK"]
