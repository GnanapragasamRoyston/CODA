"""Tests de la page de vérification des signes."""

import json
import re

from coda_pipeline.sign_page import SignCard, read_previous, render_sign_page


def card(glose, alerts=(), status="", comment=""):
    return SignCard(
        glose=glose,
        mot=glose.lower(),
        alerts=list(alerts),
        video_url=f"https://exemple.invalid/{glose}.webm",
        start_s=0.5,
        end_s=2.0,
        fps=14.0,
        frames=[{"pose": None, "left": None, "right": None, "face": None}],
        status=status,
        comment=comment,
    )


def embedded_data(page):
    match = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(match.group(1))


def test_cards_keep_review_order_and_carry_video_segment():
    page = render_sign_page([card("MERCI", alerts=["main absente 40 % du temps"]), card("BONJOUR")])
    data = embedded_data(page)
    assert [c["glose"] for c in data] == ["MERCI", "BONJOUR"]
    assert data[0]["video_url"] == "https://exemple.invalid/MERCI.webm"
    assert (data[0]["start_s"], data[0]["end_s"], data[0]["fps"]) == (0.5, 2.0, 14.0)
    assert page.index("MERCI") < page.index("BONJOUR")
    assert "main absente 40 % du temps" in page


def test_embedded_json_cannot_close_the_script_tag():
    page = render_sign_page([card("X", alerts=["</script><b>piège</b>"])])
    assert embedded_data(page)[0]["alerts"] == ["</script><b>piège</b>"]
    assert "<b>piège</b>" not in page.replace("\\u003c", "")  # rien d'interprété comme HTML


def test_previous_decisions_are_prefilled():
    page = render_sign_page([card("MERCI", status="à refaire", comment="main floue")])
    data = embedded_data(page)
    assert (data[0]["status"], data[0]["comment"]) == ("à refaire", "main floue")


def test_cards_carry_reference_frame_for_overlay_on_video():
    c = card("BONJOUR")
    c.origin, c.scale, c.image_size = (426.5, 200.0), 110.0, (853, 480)
    data = embedded_data(render_sign_page([c]))[0]
    assert (data["origin"], data["scale"], data["image_size"]) == (
        [426.5, 200.0],
        110.0,
        [853, 480],
    )


def test_page_exports_the_verification_csv_columns():
    assert "glose,statut,commentaire" in render_sign_page([card("A")])


def test_read_previous_returns_status_and_comment(tmp_path):
    path = tmp_path / "verification.csv"
    path.write_text("glose,statut,commentaire\nMERCI,à refaire,main floue\n", encoding="utf-8")
    assert read_previous(path) == {"MERCI": ("à refaire", "main floue")}
    assert read_previous(tmp_path / "absent.csv") == {}
