"""Tests du téléchargement des modèles MediaPipe, sans réseau (téléchargement simulé)."""

import hashlib

import pytest

from coda_pipeline.models import ModelSpec, ensure_model, sha256_of

CONTENT = b"faux modele"
SPEC = ModelSpec(
    name="hand",
    url="https://exemple.invalid/hand_landmarker.task",
    sha256=hashlib.sha256(CONTENT).hexdigest(),
)


def fake_fetch(content=CONTENT):
    """Simule urlretrieve : écrit `content` à l'emplacement demandé et compte les appels."""
    calls = []

    def fetch(url, dest):
        calls.append(url)
        dest.write_bytes(content)

    fetch.calls = calls
    return fetch


def test_sha256_of_matches_hashlib(tmp_path):
    path = tmp_path / "f.bin"
    path.write_bytes(CONTENT)
    assert sha256_of(path) == hashlib.sha256(CONTENT).hexdigest()


def test_ensure_model_downloads_missing_file(tmp_path):
    fetch = fake_fetch()
    path = ensure_model(SPEC, tmp_path, fetch=fetch)
    assert path == tmp_path / "hand_landmarker.task"
    assert path.read_bytes() == CONTENT
    assert fetch.calls == [SPEC.url]


def test_ensure_model_skips_valid_existing_file(tmp_path):
    (tmp_path / "hand_landmarker.task").write_bytes(CONTENT)
    fetch = fake_fetch()
    ensure_model(SPEC, tmp_path, fetch=fetch)
    assert fetch.calls == []


def test_ensure_model_replaces_corrupted_file(tmp_path):
    (tmp_path / "hand_landmarker.task").write_bytes(b"fichier tronque")
    fetch = fake_fetch()
    path = ensure_model(SPEC, tmp_path, fetch=fetch)
    assert path.read_bytes() == CONTENT
    assert fetch.calls == [SPEC.url]


def test_ensure_model_rejects_wrong_checksum_and_leaves_nothing(tmp_path):
    with pytest.raises(ValueError, match="empreinte"):
        ensure_model(SPEC, tmp_path, fetch=fake_fetch(b"autre contenu"))
    assert list(tmp_path.iterdir()) == []
