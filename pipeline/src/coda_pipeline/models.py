"""Modèles MediaPipe (.task) : téléchargement et vérification d'empreinte.

Les modèles ne sont pas commités (gros fichiers, .gitignore). On les télécharge une
fois dans pipeline/models/. On fige la version (« /1/ » dans l'URL plutôt que
« latest ») et on vérifie l'empreinte SHA-256 : si Google publiait un nouveau modèle,
les poses extraites changeraient sans qu'on le sache, et l'extraction ne serait plus
reproductible.
"""

from __future__ import annotations

import argparse
import hashlib
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from coda_pipeline.download import REPO_ROOT

DEFAULT_MODELS_DIR = REPO_ROOT / "pipeline" / "models"
BASE_URL = "https://storage.googleapis.com/mediapipe-models/"


@dataclass(frozen=True)
class ModelSpec:
    name: str
    url: str
    sha256: str

    @property
    def filename(self) -> str:
        return PurePosixPath(urlparse(self.url).path).name


# Empreintes calculées le 2026-12-13 sur les fichiers téléchargés.
# Pose : variante « heavy », la plus précise. On traite hors ligne, une seule fois,
# donc la lenteur ne coûte rien, alors qu'une épaule mal placée fausse toute la
# normalisation.
MODELS = {
    "pose": ModelSpec(
        "pose",
        BASE_URL + "pose_landmarker/pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task",
        "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b",
    ),
    "hand": ModelSpec(
        "hand",
        BASE_URL + "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
    ),
    "face": ModelSpec(
        "face",
        BASE_URL + "face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
}

Fetch = Callable[[str, Path], object]


def _urlretrieve(url: str, dest: Path) -> None:
    urllib.request.urlretrieve(url, dest)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_model(spec: ModelSpec, models_dir: Path, fetch: Fetch = _urlretrieve) -> Path:
    """Renvoie le chemin du modèle, en le (re)téléchargeant s'il manque ou est abîmé."""
    models_dir.mkdir(parents=True, exist_ok=True)
    path = models_dir / spec.filename
    if path.exists() and sha256_of(path) == spec.sha256:
        return path

    # Téléchargement dans un fichier temporaire : une coupure réseau ne laisse jamais
    # un modèle à moitié écrit sous le vrai nom.
    tmp = path.with_suffix(".part")
    try:
        fetch(spec.url, tmp)
        actual = sha256_of(tmp)
        if actual != spec.sha256:
            raise ValueError(
                f"modèle {spec.name} : empreinte inattendue ({actual}), fichier rejeté"
            )
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Télécharge les modèles MediaPipe.")
    parser.add_argument("--dir", type=Path, default=DEFAULT_MODELS_DIR)
    args = parser.parse_args()
    for spec in MODELS.values():
        path = ensure_model(spec, args.dir)
        print(f"{spec.name}: {path} (empreinte vérifiée)")


if __name__ == "__main__":
    main()
