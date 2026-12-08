"""Kiểm thử podcast (không gọi mạng, không tạo giọng thật)."""
import json

from pipeline import podcast

DIGEST = {
    "id": "2026-12-08-toi",
    "title": "Bản tin tối",
    "intro": "Chào bạn.",
    "items": [{"headline": "Tin A", "text": "Nội dung A."}, {"headline": "Tin B", "text": "Nội dung B."}],
    "outro": "Hẹn gặp lại.",
}


def test_build_segments_order():
    segs = podcast.build_segments(DIGEST)
    assert segs[0].startswith("Bản tin tối.") and "Chào bạn." in segs[0]
    assert segs[1] == "Tin A.\nNội dung A." and segs[-1] == "Hẹn gặp lại."
    assert len(segs) == 4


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
    monkeypatch.setattr(podcast, "synthesize", lambda segs, cfg: b"\xff" * 6000)
    (digests / "2026-12-08-toi.json").write_text(json.dumps(DIGEST), encoding="utf-8")
    done = dict(DIGEST, id="2026-12-08-sang", audio={"file": "audio/2026-12-08-sang.mp3"})
    (digests / "2026-12-08-sang.json").write_text(json.dumps(done), encoding="utf-8")
    audio.mkdir()
    (audio / "2026-12-08-sang.mp3").write_bytes(b"old")
    lost = dict(DIGEST, id="2026-12-07-toi", audio={"file": "audio/2026-12-07-toi.mp3"})
    (digests / "2026-12-07-toi.json").write_text(json.dumps(lost), encoding="utf-8")

    from datetime import datetime, timezone
    settings = {"podcast": {"provider": "edge", "backfill": 3, "voice": "v"}, "site_url": ""}
    made = podcast.make_podcasts(settings, datetime(2026, 12, 8, tzinfo=timezone.utc))
    assert made == ["2026-12-08-toi", "2026-12-07-toi"]   # sáng đã có file → bỏ qua; mất file → tạo lại
    d = json.loads((digests / "2026-12-08-toi.json").read_text(encoding="utf-8"))
    assert d["audio"]["file"] == "audio/2026-12-08-toi.mp3" and d["audio"]["duration_s"] == 1
    assert (audio / "2026-12-08-toi.mp3").read_bytes() == b"\xff" * 6000
    (audio / "2026-12-08-sang.mp3").unlink()                  # file không có trên máy → không đưa lên web
    assert podcast.audio_files_for_site(6) == [audio / "2026-12-08-toi.mp3", audio / "2026-12-07-toi.mp3"]
