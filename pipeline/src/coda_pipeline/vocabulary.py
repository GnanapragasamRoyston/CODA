"""Vocabulaire de CODA : chargement et contrôle de data/vocabulaire.csv.

Le vocabulaire est la liste des mots que CODA sait signer. Chaque ligne relie un mot
français à une glose (l'étiquette du signe) et à une vidéo précise de LSF_data.
Le contrôle garantit qu'on ne référence jamais une vidéo qui n'existe pas
(règle « ne jamais deviner un signe »).
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from coda_pipeline.download import DEFAULT_INDEX, REPO_ROOT, VideoEntry, read_index

DEFAULT_VOCABULARY = REPO_ROOT / "data" / "vocabulaire.csv"

# Glose en ASCII majuscule, mots séparés par un tiret : elle sert aussi de nom de
# fichier côté web (web/public/signes/<GLOSE>.json), donc pas d'accent ni d'espace.
GLOSS_PATTERN = re.compile(r"^[A-Z0-9]+(?:-[A-Z0-9]+)*$")

FIELDS = ["mot", "glose", "fichier", "signeur", "categorie"]


@dataclass(frozen=True)
class VocabularyRow:
    mot: str
    glose: str
    fichier: str
    signeur: str
    categorie: str


def suggest_gloss(word: str) -> str:
    """Propose une glose à partir du mot. Ce n'est qu'une suggestion : Royston valide."""
    text = re.sub(r"\(.*?\)", " ", word)  # « pull (vêtement) » -> « pull »
    text = text.replace("·", "")  # écriture inclusive : « ami·e·s » -> « amies »
    text = re.sub(r"(?<=ami)es\b", "s", text)  # « amies » (pluriel inclusif) -> « amis »
    text = re.sub(r"(?<=ami)e\b", "", text)
    # œ et æ sont des ligatures que NFKD ne décompose pas : sans ce remplacement,
    # l'encodage ASCII les effacerait (« sœur » -> « SUR », un autre mot).
    text = text.translate(str.maketrans({"œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE"}))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").upper()


def load_vocabulary(path: Path) -> list[VocabularyRow]:
    with path.open(encoding="utf-8", newline="") as f:
        return [VocabularyRow(**{k: r[k] for k in FIELDS}) for r in csv.DictReader(f)]


def validate_vocabulary(rows: list[VocabularyRow], available: list[VideoEntry]) -> list[str]:
    """Renvoie la liste des erreurs (vide si tout est bon), une phrase par problème."""
    known_paths = {e.path for e in available}
    errors: list[str] = []
    first_line_of_gloss: dict[str, int] = {}

    for i, r in enumerate(rows, start=2):  # ligne 1 = en-tête du CSV
        where = f"ligne {i} ({r.mot or '?'})"
        if not r.mot.strip():
            errors.append(f"{where} : mot vide")
        if not r.categorie.strip():
            errors.append(f"{where} : catégorie vide")
        if not GLOSS_PATTERN.match(r.glose):
            errors.append(f"{where} : glose « {r.glose} » mal formée (ASCII majuscule, tirets)")
        elif r.glose in first_line_of_gloss:
            errors.append(
                f"{where} : glose « {r.glose} » en double "
                f"(déjà ligne {first_line_of_gloss[r.glose]})"
            )
        else:
            first_line_of_gloss[r.glose] = i
        if r.fichier not in known_paths:
            errors.append(f"{where} : vidéo « {r.fichier} » introuvable dans LSF_data")
        parts = PurePosixPath(r.fichier).parts
        if len(parts) == 3 and parts[1] != r.signeur:
            errors.append(f"{where} : signeur « {r.signeur} » différent du dossier « {parts[1]} »")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Contrôle data/vocabulaire.csv.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    args = parser.parse_args()
    # La console Windows n'est pas en UTF-8 par défaut : les catégories accentuées
    # s'afficheraient mal, voire planteraient l'affichage.
    sys.stdout.reconfigure(encoding="utf-8")

    rows = load_vocabulary(args.vocabulary)
    errors = validate_vocabulary(rows, read_index(args.index))
    for error in errors:
        print(f"ERREUR {error}")

    print(f"{len(rows)} mots, {len(errors)} erreur(s)")
    for category, count in sorted(Counter(r.categorie for r in rows).items()):
        print(f"  {category}: {count}")
    signers = Counter(r.signeur for r in rows)
    print("signeurs : " + ", ".join(f"{s} ({n})" for s, n in signers.most_common()))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
