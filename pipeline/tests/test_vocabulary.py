import pytest

from coda_pipeline.download import VideoEntry
from coda_pipeline.vocabulary import (
    VocabularyRow,
    load_vocabulary,
    suggest_gloss,
    validate_vocabulary,
)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("bonjour", "BONJOUR"),
        ("ça va", "CA-VA"),
        ("s'il vous plait", "S-IL-VOUS-PLAIT"),
        ("ami·e", "AMI"),
        ("ami·e·s", "AMIS"),
        ("comment ?", "COMMENT"),
        ("pull (vêtement)", "PULL"),
        ("grand-mère", "GRAND-MERE"),
        ("LSF", "LSF"),
        # œ et æ ne se décomposent pas en NFKD : sans traitement, « sœur » devenait « SUR ».
        ("sœur", "SOEUR"),
        ("cœur", "COEUR"),
        ("Œil", "OEIL"),
        ("ex æquo", "EX-AEQUO"),
    ],
)
def test_suggest_gloss(word, expected):
    assert suggest_gloss(word) == expected


AVAILABLE = [
    VideoEntry("jauvert", "bonjour", "videos/jauvert/bonjour.webm"),
    VideoEntry("jauvert", "ça va", "videos/jauvert/ça va.webm"),
    VideoEntry("elix", "Lyon", "videos/elix/Lyon.webm"),
]


def row(
    mot="bonjour",
    glose="BONJOUR",
    fichier="videos/jauvert/bonjour.webm",
    signeur="jauvert",
    categorie="salutations",
):
    return VocabularyRow(
        mot=mot, glose=glose, fichier=fichier, signeur=signeur, categorie=categorie
    )


def test_valid_vocabulary_has_no_error():
    rows = [row(), row(mot="ça va", glose="CA-VA", fichier="videos/jauvert/ça va.webm")]
    assert validate_vocabulary(rows, AVAILABLE) == []


def test_duplicate_gloss_is_an_error():
    rows = [row(), row(mot="ça va", glose="BONJOUR", fichier="videos/jauvert/ça va.webm")]
    errors = validate_vocabulary(rows, AVAILABLE)
    assert len(errors) == 1
    assert "BONJOUR" in errors[0] and "double" in errors[0]


@pytest.mark.parametrize("bad", ["bonjour", "ÇA-VA", "CA VA", "-CA", "CA--VA", ""])
def test_badly_formed_gloss_is_an_error(bad):
    errors = validate_vocabulary([row(glose=bad)], AVAILABLE)
    assert any("glose" in e for e in errors)


def test_missing_video_is_an_error():
    errors = validate_vocabulary([row(fichier="videos/jauvert/inconnu.webm")], AVAILABLE)
    assert any("introuvable" in e for e in errors)


def test_signer_must_match_video_path():
    errors = validate_vocabulary(
        [row(mot="Lyon", glose="LYON", fichier="videos/elix/Lyon.webm", signeur="jauvert")],
        AVAILABLE,
    )
    assert any("signeur" in e for e in errors)


def test_empty_word_or_category_is_an_error():
    errors = validate_vocabulary([row(mot=" ", categorie="")], AVAILABLE)
    assert len(errors) == 2


def test_load_vocabulary(tmp_path):
    path = tmp_path / "vocabulaire.csv"
    path.write_text(
        "mot,glose,fichier,signeur,categorie\n"
        "ça va,CA-VA,videos/jauvert/ça va.webm,jauvert,salutations\n",
        encoding="utf-8",
    )
    assert load_vocabulary(path) == [
        row(mot="ça va", glose="CA-VA", fichier="videos/jauvert/ça va.webm")
    ]
