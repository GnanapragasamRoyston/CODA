import pytest

from coda_pipeline.download import VideoEntry, parse_tree, read_index, write_index

TREE = {
    "truncated": False,
    "tree": [
        {"path": "README.md", "type": "blob"},
        {"path": "videos", "type": "tree"},
        {"path": "videos/jauvert", "type": "tree"},
        {"path": "videos/jauvert/bonjour.webm", "type": "blob"},
        {"path": "videos/jauvert/ça va.webm", "type": "blob"},
        {"path": "videos/elix/Lyon.webm", "type": "blob"},
        {"path": "videos/jauvert/notes.txt", "type": "blob"},
        {"path": "videos/jauvert/sous/dossier.webm", "type": "blob"},
    ],
}


def test_parse_tree_keeps_only_signer_videos():
    entries = parse_tree(TREE)
    assert entries == [
        VideoEntry(signer="elix", word="Lyon", path="videos/elix/Lyon.webm"),
        VideoEntry(signer="jauvert", word="bonjour", path="videos/jauvert/bonjour.webm"),
        VideoEntry(signer="jauvert", word="ça va", path="videos/jauvert/ça va.webm"),
    ]


def test_parse_tree_refuses_truncated_tree():
    with pytest.raises(ValueError, match="tronqu"):
        parse_tree({"truncated": True, "tree": []})


def test_index_round_trip(tmp_path):
    entries = parse_tree(TREE)
    path = tmp_path / "index.csv"
    write_index(entries, path)
    assert read_index(path) == entries
