"""Kiểm thử podcast (không gọi mạng, không tạo giọng thật)."""
import json

import pytest

from pipeline import podcast

DIGEST = {
    "id": "2026-12-08-toi",
    "title": "Bản tin tối",
    "intro": "Chào bạn.",
    "items": [{"article_id": "a" * 16, "headline": "Tin A", "text": "Nội dung A."},
              {"article_id": "b" * 16, "headline": "Tin B", "text": "Nội dung B."}],
    "focus_title": "Góc xăng dầu",
    "focus_items": [{"article_id": "c" * 16, "headline": "Giá dầu", "text": "Brent tăng."}],
    "outro": "Hẹn gặp lại.",
}


def test_build_segments_order():
    segs = podcast.build_segments(DIGEST)
    assert segs[0].startswith("Bản tin tối.") and "Chào bạn." in segs[0]
    assert segs[1] == "Tin A.\nNội dung A." and segs[-1] == "Hẹn gặp lại."
    assert segs[3].startswith("Tiếp theo là Góc xăng dầu.") and "Brent tăng." in segs[3]
    assert len(segs) == 5
    script = podcast.build_script(DIGEST)
    assert [s["article_id"] for s in script] == [None, "a" * 16, "b" * 16, "c" * 16, None]
    assert script[3].get("focus") is True


def test_duration_from_bitrate():
    assert podcast.mp3_duration_s(48_000 // 8 * 90) == 90


def test_ssml_escapes_text():
    s = podcast._ssml(["A & B <x>", "C"], "vi-VN-HoaiMyNeural", "+5%", 700)
    assert "A &amp; B &lt;x&gt;" in s and '<break time="700ms"/>' in s and 'rate="+5%"' in s


def test_make_podcasts_writes_audio_and_skips_done(tmp_path, monkeypatch):
    digests, audio = tmp_path / "digests", tmp_path / "audio"
    digests.mkdir()
    monkeypatch.setattr(podcast, "DATA_DIR", tmp_path)
    monkeypatch.setattr(podcast, "DIGESTS_DIR", digests)
    monkeypatch.setattr(podcast, "AUDIO_DIR", audio)
    monkeypatch.setattr(podcast, "synthesize", lambda segs, cfg: (b"\xff" * 6000, [i * 10.0 for i in range(len(segs))]))
    (digests / "2026-12-08-toi.json").write_text(json.dumps(DIGEST), encoding="utf-8")
    done = dict(DIGEST, id="2026-12-08-sang", audio={"file": "audio/2026-12-08-sang.mp3", "voice": "v"})
    (digests / "2026-12-08-sang.json").write_text(json.dumps(done), encoding="utf-8")
    audio.mkdir()
    (audio / "2026-12-08-sang.mp3").write_bytes(b"old")
    lost = dict(DIGEST, id="2026-12-07-toi", audio={"file": "audio/2026-12-07-toi.mp3", "voice": "v"})
    (digests / "2026-12-07-toi.json").write_text(json.dumps(lost), encoding="utf-8")

    from datetime import datetime, timezone
    settings = {"podcast": {"provider": "edge", "backfill": 3, "voice": "v"}, "site_url": ""}
    made = podcast.make_podcasts(settings, datetime(2026, 12, 8, tzinfo=timezone.utc))
    assert made == ["2026-12-08-toi", "2026-12-07-toi"]   # sáng đã có file → bỏ qua; mất file → tạo lại
    d = json.loads((digests / "2026-12-08-toi.json").read_text(encoding="utf-8"))
    assert d["audio"]["file"] == "audio/2026-12-08-toi.mp3" and d["audio"]["duration_s"] == 1
    ch = d["audio"]["chapters"]
    assert [c["start"] for c in ch] == [0, 10, 20, 30, 40] and ch[1]["article_id"] == "a" * 16 and ch[3]["focus"]
    assert (audio / "2026-12-08-toi.mp3").read_bytes() == b"\xff" * 6000
    # đổi giọng → bản tin đã có podcast giọng cũ cũng được tạo lại
    settings["podcast"]["voice"] = "giọng mới"
    assert podcast.make_podcasts(settings, datetime(2026, 12, 8, tzinfo=timezone.utc)) == [
        "2026-12-08-toi", "2026-12-08-sang", "2026-12-07-toi"]
    (audio / "2026-12-08-sang.mp3").unlink()                  # file không có trên máy → không đưa lên web
    assert podcast.audio_files_for_site(6) == [audio / "2026-12-08-toi.mp3", audio / "2026-12-07-toi.mp3"]


def test_mp3_stream_encodes_resampled_audio():
    np = pytest.importorskip("numpy")
    pytest.importorskip("lameenc")
    pytest.importorskip("soxr")
    from pipeline import voice

    t = np.arange(voice.MODEL_SR * 2) / voice.MODEL_SR           # 2 giây 48 kHz
    mp3 = voice.Mp3Stream()
    data = mp3.feed(0.3 * np.sin(2 * np.pi * 220 * t)) + mp3.feed(voice.silence(1.0)) + mp3.close()
    assert data[:2] in (b"\xff\xfb", b"\xff\xf3", b"ID") and abs(podcast.mp3_duration_s(len(data)) - 3) <= 1
