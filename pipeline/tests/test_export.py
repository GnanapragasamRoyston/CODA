"""Tests de l'export des signes au format du site (SPEC § 5)."""

import json

import numpy as np

from coda_pipeline.clean import CleanSign, save_clean
from coda_pipeline.export import (
    FACE_POINTS,
    POSE_POINTS,
    SignMeta,
    export_signs,
    read_verification,
    to_frames,
)

NAN = np.nan


def make_sign(frames=2):
    pose = np.tile(np.arange(33, dtype=float)[:, None] / 100, (frames, 1, 2))
    right = np.full((frames, 21, 2), 0.123456)
    right[1] = NAN  # main droite perdue à la deuxième image
    return CleanSign(
        fps=14.0,
        source="videos/jauvert/bonjour.webm",
        trim=(3, 3 + frames),
        pose=pose,
        left=np.full((frames, 21, 2), NAN),
        right=right,
        face=np.zeros((frames, 478, 2)),
    )


def test_to_frames_keeps_upper_body_hands_and_face_subset():
    frames = to_frames(make_sign(), decimals=3)
    assert len(frames) == 2
    first = frames[0]
    assert len(first["pose"]) == len(POSE_POINTS)
    assert first["pose"][0] == [0.0, 0.0]  # nez = point 0 du squelette MediaPipe
    assert len(first["face"]) == len(FACE_POINTS) == 72
    assert first["left"] is None  # main absente = null, jamais des zéros
    assert first["right"][0] == [0.123, 0.123]
    assert frames[1]["right"] is None


def meta(glose, mot):
    return SignMeta(glose, mot, "salutations", "jauvert", f"videos/jauvert/{mot}.webm", "CC BY")


def test_read_verification(tmp_path):
    path = tmp_path / "verification.csv"
    path.write_text(
        "glose,statut,commentaire\nBONJOUR,bon,\nMERCI,à refaire,main floue\n", encoding="utf-8"
    )
    assert read_verification(path) == {"BONJOUR": "bon", "MERCI": "à refaire"}


def test_export_signs_writes_only_validated_signs_and_index(tmp_path):
    clean_dir, out_dir = tmp_path / "clean", tmp_path / "signes"
    for glose in ("BONJOUR", "MERCI"):
        save_clean(make_sign(), clean_dir / f"{glose}.npz")
    out_dir.mkdir()
    (out_dir / "ANCIEN.json").write_text("{}", encoding="utf-8")  # signe retiré depuis
    (out_dir / ".gitkeep").write_text("", encoding="utf-8")

    exported = export_signs(
        [meta("BONJOUR", "bonjour"), meta("MERCI", "merci")],
        {"BONJOUR": "bon", "MERCI": "à refaire"},
        clean_dir,
        out_dir,
        decimals=3,
    )

    assert exported == ["BONJOUR"]
    assert sorted(p.name for p in out_dir.iterdir()) == [".gitkeep", "BONJOUR.json", "index.json"]
    sign = json.loads((out_dir / "BONJOUR.json").read_text(encoding="utf-8"))
    assert sign["glose"] == "BONJOUR"
    assert sign["mot"] == "bonjour"
    assert (sign["signeur"], sign["licence"], sign["fps"]) == ("jauvert", "CC BY", 14.0)
    assert len(sign["frames"]) == 2
    index = json.loads((out_dir / "index.json").read_text(encoding="utf-8"))
    assert index["pose_points"] == [name for _, name in POSE_POINTS]
    assert index["signes"] == [
        {"glose": "BONJOUR", "mot": "bonjour", "categorie": "salutations", "images": 2}
    ]
