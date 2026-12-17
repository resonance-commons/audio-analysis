import json
import socket
import subprocess

import numpy as np
import pytest
import requests
import soundfile as sf

from audio_analysis import AnalysisError, analyze
from audio_analysis.audio import decode
from audio_analysis.cli import main, write_json
from audio_analysis.models import manifest, verified_paths


@pytest.fixture(scope="module")
def pulse_file(tmp_path_factory):
    root = tmp_path_factory.mktemp("audio")
    sr, duration = 44100, 24
    t = np.arange(sr * duration) / sr
    # C major chord, with a strongly accented 120 BPM click track.
    chord = sum(np.sin(2 * np.pi * frequency * t) for frequency in (261.626, 329.628, 391.995)) / 15
    click_t = np.arange(int(sr * 0.08)) / sr
    click = np.sin(2 * np.pi * 1100 * click_t) * np.exp(-click_t * 65)
    for i, start in enumerate(np.arange(0, duration, 0.5)):
        index = int(start * sr)
        chord[index : index + len(click)] += click * (0.6 if i % 4 == 0 else 0.3)
    path = root / "C major 120.wav"
    sf.write(path, chord, sr, subtype="FLOAT")
    return path


def assert_intervals(items, duration, cover=False):
    previous_end = 0.0
    for index, item in enumerate(items):
        assert item["start"] >= previous_end - 1e-8
        assert item["duration"] > 0
        end = item["start"] + item["duration"]
        assert end <= duration + 1e-8
        assert item["confidence"] is None
        if cover:
            assert item["start"] == pytest.approx(previous_end)
        previous_end = end
    if cover:
        assert items and items[0]["start"] == 0
        assert previous_end == pytest.approx(duration)


def test_known_signal_and_contract_offline(pulse_file, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Analysis must not use the network")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(requests, "get", denied)
    result = analyze(pulse_file, signal_only=True)
    summary = result["audio_summary"]
    assert summary["duration"] == pytest.approx(24)
    assert summary["tempo"] == pytest.approx(120, abs=3)
    assert summary["key"] == 0
    assert summary["mode"] == 1
    assert summary["time_signature"] is None
    assert result["bars"] == []
    assert result["perceptual"] is None
    assert result["schema_version"] == "1.1.0"
    assert 1 <= result["statistics"]["rhythm"]["onsets_per_second"] <= 3
    assert result["statistics"]["rhythm"]["beat_interval_cv"] < 0.15
    for name in ("beats", "segments", "sections"):
        assert_intervals(result[name], 24, cover=name != "beats")
    for segment in result["segments"]:
        assert len(segment["pitches"]) == len(segment["timbre"]) == 12
        assert 0 <= min(segment["pitches"]) <= max(segment["pitches"]) <= 1.000001
        assert 0 <= segment["loudness_max_time"] < segment["duration"]
    json.dumps(result, allow_nan=False)


def test_silence_does_not_invent_music(tmp_path):
    path = tmp_path / "silence.wav"
    sf.write(path, np.zeros(3 * 44100), 44100)
    result = analyze(path, signal_only=True)
    assert result["audio_summary"]["loudness"] is None
    assert result["audio_summary"]["tempo"] is None
    assert result["audio_summary"]["key"] is None
    assert result["beats"] == result["segments"] == []
    assert result["warnings"]
    stats = result["statistics"]
    assert stats["spectral"] is stats["tonal"] is stats["rhythm"] is None
    assert stats["dynamics"]["crest_factor_db"] is None
    assert stats["dynamics"]["rms_level_dbfs"] is None
    assert stats["dynamics"]["active_rms_window_fraction"] == 0
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("value", [0, -1, 3601, float("nan"), float("inf")])
def test_duration_limit_validation(pulse_file, value):
    with pytest.raises(AnalysisError, match="durée maximale"):
        with decode(pulse_file, value):
            pass


def test_duration_limit_rejects_instead_of_truncating(pulse_file):
    with pytest.raises(AnalysisError, match="dépasse"):
        with decode(pulse_file, 2):
            pass


def test_explicit_one_hour_limit_is_supported(pulse_file):
    with decode(pulse_file, 3600) as audio:
        assert audio.duration == pytest.approx(24)


def test_invalid_and_short_inputs(tmp_path):
    bad = tmp_path / "bad.wav"
    bad.write_text("not audio")
    with pytest.raises(AnalysisError, match="illisible"):
        with decode(bad, 30):
            pass
    short = tmp_path / "short.wav"
    sf.write(short, np.zeros(200), 44100)
    with pytest.raises(AnalysisError, match="une seconde"):
        with decode(short, 30):
            pass
    with pytest.raises(AnalysisError, match="introuvable"):
        with decode(tmp_path / "missing.wav", 30):
            pass


@pytest.mark.parametrize(
    "extension,codec",
    [
        ("flac", "flac"),
        ("mp3", "libmp3lame"),
        ("m4a", "aac"),
        ("opus", "libopus"),
    ],
)
def test_stereo_formats_resample_and_preserve_timeline(tmp_path, extension, codec):
    sr = 32000
    t = np.arange(sr * 2) / sr
    stereo = np.stack(
        [0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 660 * t)], axis=1
    )
    source = tmp_path / "entrée stéréo.wav"
    sf.write(source, stereo, sr)
    compressed = tmp_path / f"piste d’essai.{extension}"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(source), "-c:a", codec, str(compressed)],
        check=True,
        capture_output=True,
    )
    with decode(compressed, 10) as audio:
        assert audio.source["channels"] == 2
        assert audio.samples.ndim == 1
        assert len(audio.samples) / 44100 == pytest.approx(2, abs=0.08)
        assert np.isfinite(audio.samples).all()
        assert np.max(np.abs(audio.samples)) > 0.05


def test_output_is_atomic_no_overwrite_or_nonfinite(tmp_path):
    path = tmp_path / "output.json"
    write_json({"a": 1}, path)
    with pytest.raises(FileExistsError):
        write_json({"a": 2}, path)
    assert json.loads(path.read_text()) == {"a": 1}
    with pytest.raises(ValueError):
        write_json({"bad": float("nan")}, tmp_path / "bad.json")
    assert not (tmp_path / "bad.json").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["output.json"]


def test_cli_refuses_to_overwrite_input(pulse_file, capsys):
    before = pulse_file.read_bytes()
    assert main(["analyze", str(pulse_file), "--signal-only", "-o", str(pulse_file)]) == 2
    assert pulse_file.read_bytes() == before
    assert "existe déjà" in capsys.readouterr().err


def test_missing_and_corrupt_models(tmp_path):
    spec = next(iter(manifest()["models"].values()))
    with pytest.raises(AnalysisError, match="fetch-models"):
        verified_paths(tmp_path)
    (tmp_path / spec["filename"]).write_bytes(b"corrupt")
    with pytest.raises(AnalysisError, match="corrompu"):
        verified_paths(tmp_path)


@pytest.mark.models
def test_pretrained_models_run_offline_on_short_audio(pulse_file, tmp_path, monkeypatch):
    # A real network, not mocked output. Verify minimum-length/padding behavior too.
    verified_paths()
    y, sr = sf.read(pulse_file)
    path = tmp_path / "one-second.wav"
    sf.write(path, y[:sr], sr)

    def denied(*args, **kwargs):
        raise AssertionError("Inference must not use the network")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(requests, "get", denied)
    result = analyze(path)
    perceptual = result["perceptual"]
    assert perceptual is not None
    for name in ("acousticness", "danceability", "instrumentalness", "valence", "arousal"):
        assert 0 <= perceptual["scores"][name] <= 1
    assert len(perceptual["tags"]) == 50
    assert len(perceptual["genres"]) == 400
    assert len(perceptual["models"]) == 7
    embedding = perceptual["embedding"]
    assert embedding["dimensions"] == len(embedding["values"]) == 1280
    assert np.linalg.norm(embedding["values"]) == pytest.approx(1, abs=1e-6)
    assert np.isfinite(embedding["values"]).all()
    assert result["audio_summary"]["energy"] is None
    assert result["audio_summary"]["liveness"] is None
    assert result["audio_summary"]["speechiness"] is None
    json.dumps(result, allow_nan=False)
