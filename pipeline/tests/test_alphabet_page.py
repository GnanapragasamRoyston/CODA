"""Tests de la page d'étiquetage de l'alphabet."""

import json
import re

from coda_pipeline.alphabet_page import render_alphabet_page

CARDS = [
    {"id": 1, "debut_s": 1.0, "fin_s": 2.2, "etiquette": "", "box": [500, 200, 700, 400]},
    {"id": 2, "debut_s": 2.2, "fin_s": 3.0, "etiquette": "B", "box": [510, 210, 690, 390]},
]


def embedded(page):
    match = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(match.group(1))


def test_page_embeds_pieces_with_prefilled_labels_and_video():
    page = render_alphabet_page(CARDS, video_src="../../../data/raw/alphabet/v.mp4")
    assert embedded(page) == CARDS
    assert "../../../data/raw/alphabet/v.mp4" in page


def test_page_offers_letters_numbers_and_nothing():
    page = render_alphabet_page(CARDS, video_src="v.mp4")
    for label in ("A", "Z", "0", "10", "rien"):
        assert f'"{label}"' in page


def test_page_exports_the_pieces_csv_columns():
    assert "id,debut_s,fin_s,etiquette" in render_alphabet_page(CARDS, video_src="v.mp4")
