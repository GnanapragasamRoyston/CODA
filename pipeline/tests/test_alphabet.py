"""Tests du découpage de la vidéo de l'alphabet en lettres et chiffres."""

import numpy as np

from coda_pipeline.alphabet import (
    Piece,
    Segment,
    labels_to_segments,
    optimal_segments,
    read_segments,
    shape_descriptor,
    slice_raw,
    write_segments,
)
from coda_pipeline.extract import RawPoses

NAN = np.nan


def open_hand(scale=1.0, angle=0.0, offset=(0.0, 0.0)):
    """Main schématique : 21 points ; doigts tendus en éventail depuis le poignet."""
    points = np.zeros((21, 2))
    for finger in range(5):
        direction = np.deg2rad(-60 + 30 * finger)
        for joint in range(4):
            r = 1.0 + joint * 0.5
            points[1 + finger * 4 + joint] = [r * np.sin(direction), -r * np.cos(direction)]
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    return points @ rotation.T * scale + offset


def fist():
    hand = open_hand()
    for finger in range(5):
        base = hand[1 + finger * 4].copy()
        for joint in range(1, 4):
            hand[1 + finger * 4 + joint] = base * 0.8  # doigts repliés vers la paume
    return hand


def test_shape_descriptor_ignores_position_size_and_rotation():
    base = shape_descriptor(open_hand())
    moved = shape_descriptor(open_hand(scale=2.5, angle=0.7, offset=(300, 120)))
    np.testing.assert_allclose(base, moved, atol=1e-9)
    assert np.linalg.norm(base - shape_descriptor(fist())) > 0.5


def test_shape_descriptor_of_missing_hand_is_nan():
    assert np.isnan(shape_descriptor(np.full((21, 2), NAN))).all()


def test_optimal_segments_finds_the_plateaus():
    # Trois formes tenues successivement, avec un peu de bruit : 5, 7 puis 4 images.
    rng = np.random.default_rng(0)
    values = [0.0] * 5 + [3.0] * 7 + [1.0] * 4
    descriptors = np.array(values)[:, None] + rng.normal(0, 0.05, (16, 1))
    assert optimal_segments(descriptors, 3) == [(0, 5), (5, 12), (12, 16)]


def test_optimal_segments_respects_the_minimum_size():
    # Un pic d'une image (transition brève) ne doit pas prendre un morceau à lui seul.
    values = [0.0] * 6 + [9.0] + [0.0] * 3 + [2.0] * 6
    descriptors = np.array(values)[:, None]
    assert (6, 7) in optimal_segments(descriptors, 3)
    cuts = optimal_segments(descriptors, 3, min_size=3)
    assert len(cuts) == 3
    assert all(b - a >= 3 for a, b in cuts)
    assert cuts[0][0] == 0 and cuts[-1][1] == 16


def pieces(*labels):
    # Morceaux d'une seconde chacun, à partir de 10 s.
    return [Piece(i, 10.0 + i, 11.0 + i, label) for i, label in enumerate(labels)]


def test_labels_to_segments_merges_neighbours_and_skips_transitions():
    segments, problems = labels_to_segments(pieces("A", "A", "rien", "B", "0", "10"))
    assert problems == []
    assert segments == [
        Segment("LETTRE-A", "a", "alphabet", 10.0, 12.0),
        Segment("LETTRE-B", "b", "alphabet", 13.0, 14.0),
        Segment("NOMBRE-0", "0", "nombres", 14.0, 15.0),
        Segment("NOMBRE-10", "10", "nombres", 15.0, 16.0),
    ]


def test_labels_to_segments_reports_same_label_in_two_places_instead_of_choosing():
    segments, problems = labels_to_segments(pieces("A", "B", "A"))
    assert [s.glose for s in segments] == ["LETTRE-B"]
    assert problems == ["« A » étiqueté à deux endroits (10.0-11.0 s et 12.0-13.0 s)"]


def test_labels_to_segments_ignores_unlabelled_pieces():
    segments, _ = labels_to_segments(pieces("", "C"))
    assert [s.glose for s in segments] == ["LETTRE-C"]


def test_segments_round_trip(tmp_path):
    segments = [Segment("NOMBRE-10", "10", "nombres", 70.04, 71.2)]
    path = tmp_path / "segments.csv"
    write_segments(segments, path)
    assert read_segments(path) == segments


def test_slice_raw_cuts_frames_by_time():
    n = 50
    raw = RawPoses(
        fps=10.0, width=1280, height=720, source="https://exemple.invalid/v",
        pose=np.arange(n, dtype=float)[:, None, None] * np.ones((n, 33, 4)),
        left=np.zeros((n, 21, 3)), right=np.zeros((n, 21, 3)), face=np.zeros((n, 478, 3)),
    )  # fmt: skip
    part = slice_raw(raw, Segment("LETTRE-A", "a", "alphabet", 1.0, 2.0))
    assert part.frames == 10
    assert part.pose[0, 0, 0] == 10
    assert part.source == "https://exemple.invalid/v#t=1.0,2.0"


def test_unknown_label_is_reported():
    _, problems = labels_to_segments(pieces("AB"))
    assert len(problems) == 1
    assert "inconnue" in problems[0]
