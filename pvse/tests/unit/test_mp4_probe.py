"""Tests for the built-in MP4 prober (used when ffprobe is unavailable)."""

import struct

from pvse.line.probe import _boxes, _parse_moov, probe_mp4, probe_video


def _box(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + kind + payload


def _mvhd_v0(duration_s: float, timescale: int = 1000) -> bytes:
    raw = int(duration_s * timescale)
    return struct.pack(">Bxxx", 0) + b"\x00" * 8 + struct.pack(">II", timescale, raw) + b"\x00" * 80


def _mvhd_v1(duration_s: float, timescale: int = 1000) -> bytes:
    raw = int(duration_s * timescale)
    return struct.pack(">Bxxx", 1) + b"\x00" * 16 + struct.pack(">IQ", timescale, raw) + b"\x00" * 80


def _tkhd(width: float, height: float) -> bytes:
    fixed_w = int(width * 65536)
    fixed_h = int(height * 65536)
    return b"\x00" * 68 + struct.pack(">II", fixed_w, fixed_h)


def _trak(tkhd: bytes, handler: bytes = b"vide") -> bytes:
    hdlr = _box(b"hdlr", b"\x00" * 8 + handler + b"\x00" * 12)
    return _box(b"trak", _box(b"tkhd", tkhd) + _box(b"mdia", hdlr))


def test_boxes_iterates_flat_boxes():
    data = _box(b"aaaa", b"1234") + _box(b"bbbb", b"")
    kinds = [k for k, _, _ in _boxes(data)]
    assert kinds == [b"aaaa", b"bbbb"]


def test_boxes_stops_on_truncated_size():
    data = _box(b"aaaa", b"x") + b"\x00\x00\x00\x40bbbb"  # claims 64 bytes, only 8 present
    kinds = [k for k, _, _ in _boxes(data)]
    assert kinds == [b"aaaa"]


def test_boxes_supports_64bit_sizes():
    payload = b"y" * 10
    body = struct.pack(">I", 1) + b"aaaa" + struct.pack(">Q", 16 + len(payload)) + payload
    kinds = [(k, s, e) for k, s, e in _boxes(body)]
    assert kinds == [(b"aaaa", 16, 16 + len(payload))]


def test_parse_moov_version0_mvhd_and_video_track():
    moov = _box(b"moov", _box(b"mvhd", _mvhd_v0(12.5)) + _trak(_tkhd(1920.0, 1080.0)))
    info = _parse_moov(moov[8:])
    assert info == {"duration_seconds": 12.5, "width": 1920, "height": 1080}


def test_parse_moov_version1_mvhd_64bit_duration():
    moov = _box(b"moov", _box(b"mvhd", _mvhd_v1(30.0)) + _trak(_tkhd(1280.0, 720.0)))
    info = _parse_moov(moov[8:])
    assert info == {"duration_seconds": 30.0, "width": 1280, "height": 720}


def test_parse_moov_ignores_non_video_tracks():
    moov = _box(b"moov", _box(b"mvhd", _mvhd_v0(5.0)) + _trak(_tkhd(100.0, 100.0), handler=b"soun"))
    info = _parse_moov(moov[8:])
    assert info["width"] is None and info["height"] is None
    assert info["duration_seconds"] == 5.0


def test_parse_moov_none_without_mvhd_or_trak():
    assert _parse_moov(_box(b"moov", b"")) is None


def test_parse_moov_zero_timescale_is_ignored():
    body = struct.pack(">Bxxx", 0) + b"\x00" * 8 + struct.pack(">II", 0, 100) + b"\x00" * 80
    moov = _box(b"moov", _box(b"mvhd", body))
    assert _parse_moov(moov[8:]) is None


def test_probe_mp4_reads_moov_box(tmp_path):
    moov = _box(b"moov", _box(b"mvhd", _mvhd_v0(21.0)) + _trak(_tkhd(640.0, 360.0)))
    ftyp = _box(b"ftyp", b"isom")
    mdat = _box(b"mdat", b"\x00" * 32)
    path = tmp_path / "sample.mp4"
    path.write_bytes(ftyp + mdat + moov)
    assert probe_mp4(path) == {"duration_seconds": 21.0, "width": 640, "height": 360}


def test_probe_mp4_missing_file(tmp_path):
    assert probe_mp4(tmp_path / "nope.mp4") is None


def test_probe_mp4_truncated_box_returns_none(tmp_path):
    path = tmp_path / "bad.mp4"
    path.write_bytes(b"\x00\x00\x00\x40moovxxxx")  # claims 64, has 8
    assert probe_mp4(path) is None


def test_probe_video_reports_unavailable(tmp_path):
    info, source = probe_video(tmp_path / "absent.mp4")
    assert info is None and source == "unavailable"


def test_probe_video_falls_back_to_mp4_reader(tmp_path, monkeypatch):
    monkeypatch.setattr("pvse.line.probe.shutil.which", lambda name: None)
    moov = _box(b"moov", _box(b"mvhd", _mvhd_v0(9.5)) + _trak(_tkhd(320.0, 240.0)))
    path = tmp_path / "sample.mp4"
    path.write_bytes(_box(b"ftyp", b"isom") + moov)
    info, source = probe_video(path)
    assert source == "mp4"
    assert info == {"duration_seconds": 9.5, "width": 320, "height": 240}
