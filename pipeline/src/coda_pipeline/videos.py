"""Téléchargement des vidéos du vocabulaire et mesure de leur format.

Les vidéos viennent de GitHub (parlr/lsf-data), une par une : pas besoin de cloner
les 1 141 vidéos pour en utiliser 194. Elles vont dans data/raw/ (non commité).
Les mesures (résolution, images par seconde, durée) vont dans reports/videos.json :
les réglages de la suite (seuils de durée, cadence d'export) partent de ces chiffres
réels, jamais de valeurs devinées (règle 9).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import urllib.request
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from coda_pipeline.download import REPO_ROOT
from coda_pipeline.vocab_page import video_url
from coda_pipeline.vocabulary import DEFAULT_VOCABULARY, VocabularyRow, load_vocabulary

DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw"
DEFAULT_REPORT = REPO_ROOT / "reports" / "videos.json"

Fetch = Callable[[str, Path], object]


def _urlretrieve(url: str, dest: Path) -> None:
    urllib.request.urlretrieve(url, dest)


def raw_video_path(row: VocabularyRow, raw_dir: Path) -> Path:
    # Nom local = glose (ASCII) : les noms d'origine contiennent accents, espaces et
    # « ? », pénibles sous Windows et dans les URL.
    return raw_dir / row.signeur / f"{row.glose}.webm"


@dataclass
class DownloadResult:
    downloaded: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)


def download_videos(
    rows: list[VocabularyRow], raw_dir: Path, fetch: Fetch = _urlretrieve
) -> DownloadResult:
    """Télécharge les vidéos manquantes. Un échec n'arrête pas les autres : il est noté."""
    result = DownloadResult()
    for row in rows:
        path = raw_video_path(row, raw_dir)
        # Un fichier vide vient d'un téléchargement raté : on le refait.
        if path.exists() and path.stat().st_size > 0:
            result.skipped.append(row.glose)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        try:
            fetch(video_url(row.fichier), tmp)
            tmp.replace(path)
            result.downloaded.append(row.glose)
        except OSError as error:
            result.failed[row.glose] = str(error)
        finally:
            tmp.unlink(missing_ok=True)
    return result


@dataclass(frozen=True)
class VideoInfo:
    width: int  # largeur stockée dans le fichier
    height: int
    sar: float  # forme d'un pixel (largeur / hauteur) ; 1.0 = pixels carrés
    fps: float
    frames: int

    @property
    def display_width(self) -> int:
        # Largeur à l'affichage : c'est à cette largeur qu'il faut remettre l'image
        # avant MediaPipe, sinon la signeuse est vue écrasée horizontalement.
        return round(self.width * self.sar)

    @property
    def duration_s(self) -> float:
        return self.frames / self.fps


def probe_video(path: Path) -> VideoInfo:
    import cv2  # import local : OpenCV n'est installé qu'avec le groupe « extract »

    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError(f"{path.name} : vidéo illisible")
        # On compte les images en les lisant : le nombre annoncé par l'en-tête est
        # parfois faux pour les .webm.
        frames = 0
        while capture.grab():
            frames += 1
        if frames == 0:
            raise ValueError(f"{path.name} : vidéo illisible (aucune image)")
        sar_num = capture.get(cv2.CAP_PROP_SAR_NUM)
        sar_den = capture.get(cv2.CAP_PROP_SAR_DEN)
        return VideoInfo(
            width=int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            height=int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            sar=sar_num / sar_den if sar_num > 0 and sar_den > 0 else 1.0,
            fps=capture.get(cv2.CAP_PROP_FPS),
            frames=frames,
        )
    finally:
        capture.release()


def summarize_videos(infos: dict[str, VideoInfo]) -> dict:
    durations = [i.duration_s for i in infos.values()]
    return {
        "videos": len(infos),
        "stored_resolutions": dict(Counter(f"{i.width}x{i.height}" for i in infos.values())),
        "display_resolutions": dict(
            Counter(f"{i.display_width}x{i.height}" for i in infos.values())
        ),
        "fps": dict(Counter(f"{i.fps:g}" for i in infos.values())),
        "duration_s": {
            "min": round(min(durations), 3),
            "median": round(statistics.median(durations), 3),
            "max": round(max(durations), 3),
        },
        "per_video": {
            gloss: {"frames": i.frames, "duration_s": round(i.duration_s, 3)}
            for gloss, i in sorted(infos.items())
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Télécharge et mesure les vidéos.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    rows = load_vocabulary(args.vocabulary)
    result = download_videos(rows, args.raw_dir)
    print(
        f"{len(result.downloaded)} téléchargée(s), {len(result.skipped)} déjà là, "
        f"{len(result.failed)} échec(s)"
    )
    for gloss, error in result.failed.items():
        print(f"ERREUR {gloss} : {error}")

    infos = {
        row.glose: probe_video(raw_video_path(row, args.raw_dir))
        for row in rows
        if row.glose not in result.failed
    }
    summary = summarize_videos(infos)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"mesures -> {args.report}")
    for key in ("stored_resolutions", "display_resolutions", "fps", "duration_s"):
        print(f"  {key}: {summary[key]}")
    sys.exit(1 if result.failed else 0)


if __name__ == "__main__":
    main()
