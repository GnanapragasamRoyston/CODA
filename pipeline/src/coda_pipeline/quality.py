"""Score qualité : repère automatiquement les signes douteux avant la vérification.

Ce n'est pas un juge : c'est Royston qui décide « bon / à refaire ». Le score sert à
lui montrer d'abord les signes qui ont le plus de chances d'être ratés. Chaque alerte
est une phrase lisible, et les seuils viennent de config/settings.yaml (calibrés sur
les mesures réelles, voir reports/signes_qualite.json).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from coda_pipeline.clean import DEFAULT_CLEAN_DIR, CleanSign, load_clean
from coda_pipeline.download import REPO_ROOT
from coda_pipeline.settings import DEFAULT_SETTINGS, load_settings

DEFAULT_REPORT = REPO_ROOT / "reports" / "signes_qualite.json"


@dataclass(frozen=True)
class Thresholds:
    max_missing_hand_ratio: float
    max_hand_speed: float  # largeurs d'épaules par seconde
    min_duration_s: float
    max_duration_s: float
    max_missing_face_ratio: float

    @classmethod
    def from_settings(cls, quality: dict) -> Thresholds:
        missing = [key for key, value in quality.items() if value is None]
        if missing:
            raise ValueError(f"seuils qualité pas encore calibrés : {', '.join(missing)}")
        return cls(**quality)


def _missing_ratio(points: np.ndarray) -> float:
    return float(np.isnan(points[:, 0, 0]).mean())


def _max_wrist_speed(hand: np.ndarray, fps: float) -> float:
    wrist = hand[:, 0]
    # Vitesse entre deux images voisines toutes deux vues ; un trou ne crée pas de saut.
    steps = np.linalg.norm(np.diff(wrist, axis=0), axis=1) * fps
    steps = steps[~np.isnan(steps)]
    return float(steps.max()) if len(steps) else 0.0


def sign_metrics(sign: CleanSign) -> dict:
    return {
        "frames": sign.frames,
        "duration_s": round(sign.frames / sign.fps, 3),
        # Main la mieux suivie : dans un signe à une main, l'autre peut rester au repos,
        # hors champ, sans que ce soit un défaut.
        "missing_hand_ratio": round(min(_missing_ratio(sign.left), _missing_ratio(sign.right)), 3),
        "max_hand_speed": round(
            max(_max_wrist_speed(sign.left, sign.fps), _max_wrist_speed(sign.right, sign.fps)), 3
        ),
        "missing_face_ratio": round(_missing_ratio(sign.face), 3),
    }


def _percent(ratio: float) -> str:
    return f"{round(ratio * 100)} %"


def alerts(metrics: dict, thresholds: Thresholds) -> list[str]:
    found = []
    if metrics["missing_hand_ratio"] > thresholds.max_missing_hand_ratio:
        found.append(f"main absente {_percent(metrics['missing_hand_ratio'])} du temps")
    if metrics["max_hand_speed"] > thresholds.max_hand_speed:
        found.append(
            f"saut brusque d'une main ({metrics['max_hand_speed']:.1f} largeurs d'épaules/s)"
        )
    if metrics["duration_s"] < thresholds.min_duration_s:
        found.append(f"signe très court ({metrics['duration_s']:.2f} s)")
    if metrics["duration_s"] > thresholds.max_duration_s:
        found.append(f"signe très long ({metrics['duration_s']:.2f} s)")
    if metrics["missing_face_ratio"] > thresholds.max_missing_face_ratio:
        found.append(f"visage absent {_percent(metrics['missing_face_ratio'])} du temps")
    return found


def sort_for_review(report: dict[str, dict]) -> list[str]:
    """Ordre de la page de vérification : le plus d'alertes d'abord, puis mains absentes."""
    return sorted(
        report,
        key=lambda name: (
            -len(report[name]["alerts"]),
            -report[name]["metrics"]["missing_hand_ratio"],
            name,
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Calcule le score qualité des signes.")
    parser.add_argument("--clean-dir", type=Path, default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    thresholds = Thresholds.from_settings(load_settings(args.settings)["quality"])
    signs = {}
    for path in sorted(args.clean_dir.glob("*.npz")):
        metrics = sign_metrics(load_clean(path))
        signs[path.stem] = {"metrics": metrics, "alerts": alerts(metrics, thresholds)}

    order = sort_for_review(signs)
    flagged = [name for name in order if signs[name]["alerts"]]
    report = {
        "thresholds": asdict(thresholds),
        "signs_total": len(signs),
        "signs_with_alerts": len(flagged),
        "review_order": order,
        "signs": signs,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(signs)} signe(s), {len(flagged)} avec au moins une alerte -> {args.report}")
    for name in flagged[:15]:
        print(f"  {name}: {' ; '.join(signs[name]['alerts'])}")


if __name__ == "__main__":
    main()
