"""Tests des commandes (`python -m coda_pipeline.<module>`), sans réseau."""

import sys

import pytest

from coda_pipeline import download, vocab_page, vocabulary

INDEX = "signer,word,path\njauvert,bonjour,videos/jauvert/bonjour.webm\n"
VOCAB_HEADER = "mot,glose,fichier,signeur,categorie\n"


def run_main(monkeypatch, module, *args):
    monkeypatch.setattr(sys, "argv", ["prog", *map(str, args)])
    module.main()


def test_download_main_writes_index(monkeypatch, tmp_path, capsys):
    tree = {"tree": [{"path": "videos/jauvert/bonjour.webm", "type": "blob"}]}
    monkeypatch.setattr(download, "fetch_tree", lambda: tree)
    out = tmp_path / "index.csv"
    run_main(monkeypatch, download, "--out", out)
    assert out.read_text(encoding="utf-8") == INDEX
    assert "jauvert: 1" in capsys.readouterr().out


def test_vocabulary_main_succeeds_on_valid_file(monkeypatch, tmp_path, capsys):
    (tmp_path / "index.csv").write_text(INDEX, encoding="utf-8")
    (tmp_path / "vocab.csv").write_text(
        VOCAB_HEADER + "bonjour,BONJOUR,videos/jauvert/bonjour.webm,jauvert,salutations\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exit_info:
        run_main(
            monkeypatch,
            vocabulary,
            "--vocabulary",
            tmp_path / "vocab.csv",
            "--index",
            tmp_path / "index.csv",
        )
    assert exit_info.value.code == 0
    assert "1 mots, 0 erreur(s)" in capsys.readouterr().out


def test_vocabulary_main_fails_on_invalid_file(monkeypatch, tmp_path, capsys):
    (tmp_path / "index.csv").write_text(INDEX, encoding="utf-8")
    (tmp_path / "vocab.csv").write_text(
        VOCAB_HEADER + "chat,CHAT,videos/jauvert/chat.webm,jauvert,animaux\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit) as exit_info:
        run_main(
            monkeypatch,
            vocabulary,
            "--vocabulary",
            tmp_path / "vocab.csv",
            "--index",
            tmp_path / "index.csv",
        )
    assert exit_info.value.code == 1
    assert "introuvable" in capsys.readouterr().out


def test_vocab_page_main_writes_html(monkeypatch, tmp_path):
    (tmp_path / "index.csv").write_text(INDEX, encoding="utf-8")
    (tmp_path / "vocab.csv").write_text(
        VOCAB_HEADER + "bonjour,BONJOUR,videos/jauvert/bonjour.webm,jauvert,salutations\n",
        encoding="utf-8",
    )
    out = tmp_path / "sous-dossier" / "page.html"
    run_main(
        monkeypatch,
        vocab_page,
        "--vocabulary",
        tmp_path / "vocab.csv",
        "--index",
        tmp_path / "index.csv",
        "--out",
        out,
    )
    assert "BONJOUR" in out.read_text(encoding="utf-8")


def test_vocab_page_main_refuses_invalid_vocabulary(monkeypatch, tmp_path, capsys):
    # Deux lignes avec la même glose partageraient les mêmes boutons dans la page.
    (tmp_path / "index.csv").write_text(INDEX, encoding="utf-8")
    line = "bonjour,BONJOUR,videos/jauvert/bonjour.webm,jauvert,salutations\n"
    (tmp_path / "vocab.csv").write_text(VOCAB_HEADER + line + line, encoding="utf-8")
    out = tmp_path / "page.html"
    with pytest.raises(SystemExit) as exit_info:
        run_main(
            monkeypatch,
            vocab_page,
            "--vocabulary",
            tmp_path / "vocab.csv",
            "--index",
            tmp_path / "index.csv",
            "--out",
            out,
        )
    assert exit_info.value.code == 1
    assert not out.exists()
    assert "double" in capsys.readouterr().out
