"""Tests du téléchargement des vidéos du vocabulaire et de leurs mesures, sans réseau."""

import pytest

from coda_pipeline.videos import (
    VideoInfo,
    download_videos,
    probe_video,
    raw_video_path,
    summarize_videos,
)
from coda_pipeline.vocabulary import VocabularyRow

BONJOUR = VocabularyRow("bonjour", "BONJOUR", "videos/jauvert/bonjour.webm", "jauvert", "salut")
CA_VA = VocabularyRow("ça va", "CA-VA", "videos/jauvert/ça va.webm", "jauvert", "salut")


def fake_fetch(fail_on=()):
    calls = []

    def fetch(url, dest):
        calls.append(url)
        if any(word in url for word in fail_on):
            dest.write_bytes(b"moitie")  # coupure en plein téléchargement
            raise OSError("réseau coupé")
        dest.write_bytes(b"webm")

    fetch.calls = calls
    return fetch


def test_raw_video_path_uses_ascii_gloss_as_filename(tmp_path):
    # La glose (ASCII) évite les accents et espaces dans les chemins Windows.
    assert raw_video_path(CA_VA, tmp_path) == tmp_path / "jauvert" / "CA-VA.webm"


def test_download_videos_fetches_missing_and_skips_existing(tmp_path):
    existing = raw_video_path(BONJOUR, tmp_path)
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"deja la")
    fetch = fake_fetch()

    result = download_videos([BONJOUR, CA_VA], tmp_path, fetch=fetch)

    assert result.downloaded == ["CA-VA"]
    assert result.skipped == ["BONJOUR"]
    assert result.failed == {}
    assert fetch.calls == [
        "https://raw.githubusercontent.com/parlr/lsf-data/master/videos/jauvert/%C3%A7a%20va.webm"
    ]
    assert raw_video_path(CA_VA, tmp_path).read_bytes() == b"webm"


def test_download_videos_records_failure_and_continues(tmp_path):
    result = download_videos([CA_VA, BONJOUR], tmp_path, fetch=fake_fetch(fail_on=["va"]))

    assert result.downloaded == ["BONJOUR"]
    assert list(result.failed) == ["CA-VA"]
    assert "réseau coupé" in result.failed["CA-VA"]
    # Aucun fichier à moitié écrit ne doit rester : il serait pris pour une vraie vidéo.
    assert sorted(p.name for p in (tmp_path / "jauvert").iterdir()) == ["BONJOUR.webm"]


def test_download_videos_refetches_empty_file(tmp_path):
    empty = raw_video_path(BONJOUR, tmp_path)
    empty.parent.mkdir(parents=True)
    empty.write_bytes(b"")
    result = download_videos([BONJOUR], tmp_path, fetch=fake_fetch())
    assert result.downloaded == ["BONJOUR"]


def test_video_info_corrects_non_square_pixels():
    # Vidéos jauvert : stockées en 640x480, pixels 853:640, affichées en 853x480.
    info = VideoInfo(width=640, height=480, sar=853 / 640, fps=14.0, frames=35)
    assert info.display_width == 853
    assert info.duration_s == pytest.approx(2.5)


def test_summarize_videos_counts_formats_and_durations():
    infos = {
        "A": VideoInfo(640, 480, 853 / 640, 14.0, 14),
        "B": VideoInfo(640, 480, 853 / 640, 14.0, 28),
        "C": VideoInfo(640, 480, 853 / 640, 14.0, 42),
    }
    summary = summarize_videos(infos)
    assert summary["videos"] == 3
    assert summary["stored_resolutions"] == {"640x480": 3}
    assert summary["display_resolutions"] == {"853x480": 3}
    assert summary["fps"] == {"14": 3}
    assert summary["duration_s"] == {"min": 1.0, "median": 2.0, "max": 3.0}
    assert summary["per_video"]["B"] == {"frames": 28, "duration_s": 2.0}


def test_probe_video_reads_real_file(tmp_path):
    cv2 = pytest.importorskip("cv2")  # OpenCV n'est installé qu'avec le groupe « extract »
    np = pytest.importorskip("numpy")
    path = tmp_path / "test.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (64, 48))
    for _ in range(5):
        writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
    writer.release()

    info = probe_video(path)

    assert (info.width, info.height, info.frames) == (64, 48, 5)
    assert info.fps == pytest.approx(10.0)
    assert info.sar == pytest.approx(1.0)  # pas d'info de pixels -> pixels carrés


def test_probe_video_refuses_unreadable_file(tmp_path):
    pytest.importorskip("cv2")
    bad = tmp_path / "pas-une-video.webm"
    bad.write_bytes(b"n'importe quoi")
    with pytest.raises(ValueError, match="illisible"):
        probe_video(bad)
