from coda_pipeline.vocab_page import render_vocabulary_page, video_url
from coda_pipeline.vocabulary import VocabularyRow


def test_video_url_encodes_each_path_segment():
    assert video_url("videos/jauvert/ça va.webm") == (
        "https://raw.githubusercontent.com/parlr/lsf-data/master/videos/jauvert/%C3%A7a%20va.webm"
    )
    assert video_url("videos/jauvert/comment ?.webm").endswith("/comment%20%3F.webm")


def test_page_lists_every_word_grouped_by_category():
    rows = [
        VocabularyRow(
            "bonjour", "BONJOUR", "videos/jauvert/bonjour.webm", "jauvert", "salutations"
        ),
        VocabularyRow("maman", "MAMAN", "videos/jauvert/maman.webm", "jauvert", "famille"),
    ]
    html = render_vocabulary_page(rows)
    assert html.startswith("<!DOCTYPE html>")
    assert "BONJOUR" in html and "MAMAN" in html
    assert html.index("salutations") < html.index("famille")  # ordre du CSV conservé
    assert "2 mots" in html


def test_category_split_in_csv_gives_a_single_section():
    rows = [
        VocabularyRow("bonjour", "BONJOUR", "videos/jauvert/bonjour.webm", "jauvert", "salut"),
        VocabularyRow("maman", "MAMAN", "videos/jauvert/maman.webm", "jauvert", "famille"),
        VocabularyRow("merci", "MERCI", "videos/jauvert/merci.webm", "jauvert", "salut"),
    ]
    html = render_vocabulary_page(rows)
    assert html.count("<h2>salut</h2>") == 1
    # MERCI est rangé avec BONJOUR, avant la section famille.
    assert html.index("MERCI") < html.index("<h2>famille</h2>")


def test_page_escapes_html_in_words():
    rows = [VocabularyRow("<b>x</b>", "X", "videos/jauvert/x.webm", "jauvert", "test")]
    html = render_vocabulary_page(rows)
    assert "<b>x</b>" not in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html
