"""Tests du nettoyage et de la normalisation, sur des squelettes fabriqués à la main."""

import numpy as np
import pytest

from coda_pipeline.clean import active_range, clean_sign, fill_short_gaps, smooth
from coda_pipeline.extract import LEFT_SHOULDER, LEFT_WRIST, RIGHT_SHOULDER, RIGHT_WRIST, RawPoses
from coda_pipeline.normalize import normalize_points, shoulder_frame

NAN = np.nan


def track(values):
    """Piste d'un seul point en x (y = 0) : (images, 1, 2). None = point absent."""
    return np.array([[[NAN, NAN]] if v is None else [[v, 0.0]] for v in values])


# --- normalisation ---------------------------------------------------------------------


def test_shoulder_frame_uses_median_over_frames():
    pose = np.full((3, 33, 2), NAN)
    pose[:, LEFT_SHOULDER] = [[300, 200], [300, 200], [310, 200]]
    pose[:, RIGHT_SHOULDER] = [[100, 200], [100, 200], [90, 200]]
    center, width = shoulder_frame(pose)
    np.testing.assert_allclose(center, [200, 200])
    assert width == pytest.approx(200)


def test_shoulder_frame_refuses_sign_without_shoulders():
    with pytest.raises(ValueError, match="épaules"):
        shoulder_frame(np.full((3, 33, 2), NAN))


def test_normalize_points_moves_origin_and_scales_by_shoulder_width():
    points = np.array([[[400.0, 200.0], [200.0, 300.0], [NAN, NAN]]])
    normalized = normalize_points(points, center=np.array([200.0, 200.0]), width=200.0)
    np.testing.assert_allclose(normalized, [[[1.0, 0.0], [0.0, 0.5], [NAN, NAN]]])


# --- trous et lissage ---------------------------------------------------------------------


def test_fill_short_gaps_interpolates_inside_short_holes():
    filled = fill_short_gaps(track([0, None, None, 3]), max_gap=2)
    np.testing.assert_allclose(filled[:, 0, 0], [0, 1, 2, 3])


def test_fill_short_gaps_leaves_long_holes_and_edges_empty():
    filled = fill_short_gaps(track([None, 0, None, None, None, 4, None]), max_gap=2)
    # Trou de 3 images > 2 : on n'invente pas le mouvement. Bords : rien à quoi se raccrocher.
    assert np.isnan(filled[[0, 2, 3, 4, 6], 0, 0]).all()
    np.testing.assert_allclose(filled[[1, 5], 0, 0], [0, 4])


def test_smooth_uses_neighbours_and_keeps_edges_and_holes():
    smoothed = smooth(track([0, 4, 0, 0, None, 8]))
    # Image 1 : (0 + 2*4 + 0) / 4 = 2. Images à côté d'un trou ou au bord : inchangées.
    np.testing.assert_allclose(smoothed[:4, 0, 0], [0, 2, 1, 0])
    assert np.isnan(smoothed[4, 0, 0])
    assert smoothed[5, 0, 0] == 8


# --- découpe du repos ---------------------------------------------------------------------


def test_active_range_keeps_frames_where_a_wrist_is_raised_plus_margin():
    # y vers le bas : un poignet au-dessus de la ligne de repos (y < 1.5) = la signeuse signe.
    left_y = np.array([2.0, 2.0, 2.0, 1.0, 0.5, 2.0, 2.0, 2.0])
    right_y = np.full(8, 2.0)
    assert active_range(left_y, right_y, rest_y=1.5, margin=1) == (2, 6)


def test_active_range_keeps_everything_when_never_raised():
    # Rien de détecté comme « levé » : on ne coupe pas, le score qualité le signalera.
    assert active_range(np.full(5, 2.0), np.full(5, NAN), rest_y=1.5, margin=1) == (0, 5)


# --- chaîne complète ----------------------------------------------------------------------


def make_raw(frames=6):
    pose = np.full((frames, 33, 4), NAN, dtype=np.float32)
    pose[:, LEFT_SHOULDER, :2] = [300, 200]
    pose[:, RIGHT_SHOULDER, :2] = [100, 200]
    pose[:, LEFT_WRIST, :2] = [300, 600]  # au repos (bras le long du corps)
    pose[:, RIGHT_WRIST, :2] = [100, 600]
    pose[2:4, RIGHT_WRIST, :2] = [150, 150]  # main droite levée aux images 2 et 3
    right = np.full((frames, 21, 3), NAN, dtype=np.float32)
    right[2:4, :, :2] = [150, 150]
    return RawPoses(
        fps=14.0,
        width=853,
        height=480,
        source="videos/jauvert/x.webm",
        pose=pose,
        left=np.full((frames, 21, 3), NAN, dtype=np.float32),
        right=right,
        face=np.full((frames, 478, 3), NAN, dtype=np.float32),
    )


def test_clean_sign_normalizes_trims_and_keeps_missing_hand_as_nan():
    sign = clean_sign(make_raw(), rest_y=1.5, margin=1, max_gap=2)
    assert sign.fps == 14.0
    assert sign.frames == 4  # images 1 à 4 : actives (2, 3) + une de marge de chaque côté
    np.testing.assert_allclose(sign.pose[0, LEFT_SHOULDER], [0.5, 0.0])
    np.testing.assert_allclose(sign.right[1, 0], [-0.25, -0.25])
    assert np.isnan(sign.left).all()
    assert sign.pose.shape[-1] == 2  # 2D : x, y
    # Le repère est gardé : il permet de redessiner le squelette par-dessus la vidéo.
    assert sign.origin == (200.0, 200.0)
    assert sign.scale == 200.0
    assert sign.image_size == (853, 480)


def test_clean_sign_round_trip_keeps_reference_frame(tmp_path):
    from coda_pipeline.clean import load_clean, save_clean

    sign = clean_sign(make_raw(), rest_y=1.5, margin=1, max_gap=2)
    save_clean(sign, tmp_path / "X.npz")
    loaded = load_clean(tmp_path / "X.npz")
    assert (loaded.origin, loaded.scale, loaded.image_size) == ((200.0, 200.0), 200.0, (853, 480))
    assert loaded.trim == (1, 5)
