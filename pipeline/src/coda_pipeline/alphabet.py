"""Alphabet et chiffres de la vidéo « Alphabet et Chiffres en LSF » (Laura Jauvert).

Un découpage entièrement automatique n'est pas fiable sur cette vidéo (mesuré le
2026-12-13) : la signeuse n'enchaîne pas les lettres à un rythme régulier, et les chiffres
commencent à 0. Nommer les morceaux « dans l'ordre » aurait donné de faux signes
(règle 7). On procède donc en trois temps :

1. `candidates` : la vidéo est découpée en plus de morceaux qu'il n'y a de lettres, par
   segmentation optimale (chaque morceau a une forme de main la plus homogène possible).
   Chaque lettre tombe ainsi entière dans au moins un morceau. Une page permet à Royston
   d'étiqueter chaque morceau en le comparant à un tableau de l'alphabet LSF.
2. `segments` : ses étiquettes deviennent data/alphabet_segments.csv. Deux morceaux
   voisins de même étiquette sont fusionnés ; une même étiquette à deux endroits est
   signalée au lieu d'être tranchée au hasard.
3. `cut` : un fichier de poses par lettre ou chiffre, traité ensuite comme les signes.
"""

from __future__ import annotations

import argparse
import csv
import string
import sys
from dataclasses import dataclass, replace
from itertools import combinations, groupby, pairwise
from pathlib import Path

import numpy as np

from coda_pipeline.download import REPO_ROOT
from coda_pipeline.extract import (
    ALPHABET_NAME,
    LEFT_WRIST,
    RIGHT_WRIST,
    RawPoses,
    load_raw,
    save_raw,
)
from coda_pipeline.extract import DEFAULT_OUT_DIR as DEFAULT_RAW_POSES_DIR
from coda_pipeline.settings import DEFAULT_SETTINGS, load_settings

DEFAULT_SEGMENTS = REPO_ROOT / "data" / "alphabet_segments.csv"
DEFAULT_PIECES = REPO_ROOT / "data" / "alphabet_morceaux.csv"
LETTERS = list(string.ascii_uppercase)
NUMBERS = [str(n) for n in range(11)]  # la vidéo compte de 0 à 10
NOTHING = "rien"  # morceau de transition ou de repos

# Points de la main comparés deux à deux : poignet, bases et bouts des doigts, plus le
# milieu du pouce (sa position distingue plusieurs lettres).
SHAPE_POINTS = [0, 2, 4, 5, 8, 9, 12, 13, 16, 17, 20]
PALM = (0, 9)  # poignet -> base du majeur : la taille de la main


@dataclass(frozen=True)
class Segment:
    glose: str
    mot: str
    categorie: str
    debut_s: float
    fin_s: float


@dataclass(frozen=True)
class Piece:
    """Morceau candidat de la vidéo, avec l'étiquette choisie par Royston (vide sinon)."""

    id: int
    debut_s: float
    fin_s: float
    etiquette: str = ""


def shape_descriptor(hand: np.ndarray) -> np.ndarray:
    """Distances entre points de la main, divisées par la taille de la paume.

    Ne dépend ni de la position, ni de la taille, ni de la rotation de la main : seule
    la forme compte. Les lettres J et Z, tracées dans l'air, gardent donc une forme
    stable pendant leur mouvement.
    """
    palm = np.linalg.norm(hand[PALM[0], :2] - hand[PALM[1], :2])
    distances = [
        np.linalg.norm(hand[a, :2] - hand[b, :2]) for a, b in combinations(SHAPE_POINTS, 2)
    ]
    return np.array(distances) / palm


def optimal_segments(descriptors: np.ndarray, k: int, min_size: int = 1) -> list[tuple[int, int]]:
    """Découpe la suite en k morceaux contigus [début, fin[ les plus homogènes possible.

    Programmation dynamique classique : on minimise la somme, sur les morceaux, des écarts
    au carré à la moyenne du morceau. Les sommes cumulées donnent le coût d'un morceau
    en temps constant. min_size interdit les morceaux trop courts : sans lui, chaque
    transition brève prend un morceau à elle seule, et il en manque pour les lettres.
    """
    n = len(descriptors)
    if n < k * min_size:
        raise ValueError(f"{n} images : trop peu pour {k} morceaux de {min_size} images")
    sums = np.vstack([np.zeros(descriptors.shape[1]), np.cumsum(descriptors, axis=0)])
    squares = np.concatenate([[0.0], np.cumsum((descriptors**2).sum(axis=1))])
    best = np.full((k + 1, n + 1), np.inf)
    best[0, 0] = 0.0
    previous = np.zeros((k + 1, n + 1), dtype=int)
    for end in range(1, n + 1):
        starts = np.arange(end)
        sizes = end - starts
        segment_sums = sums[end] - sums[starts]
        costs = squares[end] - squares[starts] - (segment_sums**2).sum(axis=1) / sizes
        costs[sizes < min_size] = np.inf
        for m in range(1, k + 1):
            totals = best[m - 1, :end] + costs
            previous[m, end] = int(np.argmin(totals))
            best[m, end] = totals[previous[m, end]]
    cuts = [n]
    for m in range(k, 0, -1):
        cuts.append(previous[m, cuts[-1]])
    cuts.reverse()
    return [(int(a), int(b)) for a, b in pairwise(cuts)]


def _descriptors(hand: np.ndarray, active: np.ndarray) -> np.ndarray:
    # Main absente ou au repos : forme « nulle », pour qu'elle ne compte pas comme un geste.
    size = len(list(combinations(SHAPE_POINTS, 2)))
    return np.array(
        [
            shape_descriptor(h) if is_active and not np.isnan(h[0, 0]) else np.zeros(size)
            for h, is_active in zip(hand, active, strict=True)
        ]
    )


def candidate_pieces(raw: RawPoses, config: dict) -> list[Piece]:
    """Découpe les parties « lettres » et « chiffres » en morceaux candidats."""
    shoulders = (raw.pose[:, 11, :2] + raw.pose[:, 12, :2]) / 2
    width = np.linalg.norm(raw.pose[:, 11, :2] - raw.pose[:, 12, :2], axis=1)
    raised = {
        side: (raw.pose[:, wrist, 1] - shoulders[:, 1]) / width < config["rest_y"]
        for side, wrist in (("left", LEFT_WRIST), ("right", RIGHT_WRIST))
    }
    hands = {"left": raw.left[..., :2], "right": raw.right[..., :2]}
    pieces: list[Piece] = []
    for key, count_key in (("letters_s", "letters_pieces"), ("numbers_s", "numbers_pieces")):
        start, end = (round(s * raw.fps) for s in config[key])
        # La main qui épelle est celle qui est levée le plus souvent.
        main = max(hands, key=lambda side: int(raised[side][start:end].sum()))
        other = "left" if main == "right" else "right"
        active = np.flatnonzero(raised[main][start:end])
        start, end = start + active[0], start + active[-1] + 1  # sans le repos autour
        descriptors = np.hstack(
            [
                _descriptors(hands[main][start:end], raised[main][start:end]),
                # Chiffres 6 à 10 : la seconde main compte aussi, quand elle est levée.
                _descriptors(hands[other][start:end], raised[other][start:end]),
            ]
        )
        min_size = max(1, round(config["min_piece_s"] * raw.fps))
        for a, b in optimal_segments(descriptors, config[count_key], min_size):
            begin_s, end_s = round((start + a) / raw.fps, 2), round((start + b) / raw.fps, 2)
            pieces.append(Piece(len(pieces) + 1, begin_s, end_s))
    return pieces


def _segment_for(label: str, start: float, end: float) -> Segment:
    if label in LETTERS:
        return Segment(f"LETTRE-{label}", label.lower(), "alphabet", start, end)
    return Segment(f"NOMBRE-{label}", label, "nombres", start, end)


def labels_to_segments(pieces: list[Piece]) -> tuple[list[Segment], list[str]]:
    """Transforme les étiquettes de Royston en segments ; renvoie aussi les problèmes."""
    problems = [
        f"morceau {p.id} : étiquette « {p.etiquette} » inconnue"
        for p in pieces
        if p.etiquette and p.etiquette not in [*LETTERS, *NUMBERS, NOTHING]
    ]
    # Morceaux voisins de même étiquette = une seule lettre coupée en deux : on fusionne.
    runs: dict[str, list[tuple[float, float]]] = {}
    ordered = sorted(pieces, key=lambda p: p.debut_s)
    for label, group in groupby(ordered, key=lambda p: p.etiquette):
        group = list(group)
        if label in [*LETTERS, *NUMBERS]:
            runs.setdefault(label, []).append((group[0].debut_s, group[-1].fin_s))
    segments = []
    for label, places in runs.items():
        if len(places) > 1:
            where = " et ".join(f"{a:.1f}-{b:.1f} s" for a, b in places)
            problems.append(f"« {label} » étiqueté à deux endroits ({where})")
            continue
        segments.append(_segment_for(label, *places[0]))
    return sorted(segments, key=lambda s: s.debut_s), problems


def write_pieces(pieces: list[Piece], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "debut_s", "fin_s", "etiquette"])
        writer.writerows((p.id, p.debut_s, p.fin_s, p.etiquette) for p in pieces)


def read_pieces(path: Path) -> list[Piece]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            Piece(int(r["id"]), float(r["debut_s"]), float(r["fin_s"]), r["etiquette"].strip())
            for r in csv.DictReader(f)
        ]


def write_segments(segments: list[Segment], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["glose", "mot", "categorie", "debut_s", "fin_s"])
        writer.writerows((s.glose, s.mot, s.categorie, s.debut_s, s.fin_s) for s in segments)


def read_segments(path: Path) -> list[Segment]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            Segment(r["glose"], r["mot"], r["categorie"], float(r["debut_s"]), float(r["fin_s"]))
            for r in csv.DictReader(f)
        ]


def slice_raw(raw: RawPoses, segment: Segment) -> RawPoses:
    start, end = round(segment.debut_s * raw.fps), round(segment.fin_s * raw.fps)
    return replace(
        raw,
        source=f"{raw.source}#t={segment.debut_s},{segment.fin_s}",
        pose=raw.pose[start:end],
        left=raw.left[start:end],
        right=raw.right[start:end],
        face=raw.face[start:end],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Alphabet et chiffres : découpage.")
    parser.add_argument("action", choices=["candidates", "segments", "cut"])
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_POSES_DIR)
    parser.add_argument("--pieces", type=Path, default=DEFAULT_PIECES)
    parser.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS)
    parser.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS)
    parser.add_argument("--force", action="store_true", help="écrase des étiquettes déjà là")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    raw = load_raw(args.raw_dir / f"{ALPHABET_NAME}.npz")
    if args.action == "candidates":
        from coda_pipeline.alphabet_page import write_alphabet_page

        if args.pieces.exists() and not args.force:
            pieces = read_pieces(args.pieces)  # on garde les étiquettes déjà posées
        else:
            pieces = candidate_pieces(raw, load_settings(args.settings)["alphabet"])
            write_pieces(pieces, args.pieces)
        page = write_alphabet_page(pieces, raw)
        print(f"{len(pieces)} morceaux -> {args.pieces}\npage d'étiquetage -> {page}")
    elif args.action == "segments":
        segments, problems = labels_to_segments(read_pieces(args.pieces))
        for problem in problems:
            print(f"ERREUR {problem}")
        write_segments(segments, args.segments)
        missing = [x for x in [*LETTERS, *NUMBERS] if not any(s.mot == x.lower() for s in segments)]
        print(f"{len(segments)} lettres et chiffres -> {args.segments}")
        if missing:
            print(f"pas encore étiquetés : {' '.join(missing)}")
        sys.exit(1 if problems else 0)
    else:
        segments = read_segments(args.segments)
        for segment in segments:
            save_raw(slice_raw(raw, segment), args.raw_dir / f"{segment.glose}.npz")
        print(f"{len(segments)} lettres et chiffres découpés -> {args.raw_dir}")


if __name__ == "__main__":
    main()
