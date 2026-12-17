"""Validate measurable signal properties rather than snapshotting model guesses."""

import json

import numpy as np
import pytest
import soundfile as sf

from audio_analysis import analyze


@pytest.fixture(scope="module")
def measurements(tmp_path_factory):
    root = tmp_path_factory.mktemp("statistics")
    sr = 44100
    t = np.arange(sr * 4) / sr
    sine = np.sin(2 * np.pi * 440 * t)
    signals = {
        "sine": 0.25 * sine,
        "louder_sine": 0.5 * sine,
        "noise": 0.1 * np.random.default_rng(42).normal(size=len(t)),
        "dynamic_sine": np.where(t < 2, 0.05, 0.5) * sine,
    }
    results = {}
    for name, samples in signals.items():
        path = root / f"{name}.wav"
        sf.write(path, samples, sr, subtype="FLOAT")
        results[name] = analyze(path, signal_only=True)
        json.dumps(results[name], allow_nan=False)
    return results


def test_sine_frequency_and_crest_factor(measurements):
    stats = measurements["sine"]["statistics"]
    assert stats["spectral"]["centroid_hz"]["p50"] == pytest.approx(440, abs=10)
    assert stats["spectral"]["rolloff_85_hz"]["p50"] == pytest.approx(440, abs=20)
    assert stats["dynamics"]["crest_factor_db"] == pytest.approx(10 * np.log10(2), abs=0.01)
    assert stats["dynamics"]["rms_range_db_p95_p05"] < 0.01
    assert stats["spectral"]["zero_crossing_rate"]["p50"] == pytest.approx(880 / 22050, abs=0.002)


def test_gain_changes_level_but_not_crest_factor(measurements):
    quiet = measurements["sine"]["statistics"]["dynamics"]
    loud = measurements["louder_sine"]["statistics"]["dynamics"]
    assert loud["rms_level_dbfs"]["mean"] - quiet["rms_level_dbfs"]["mean"] == pytest.approx(
        20 * np.log10(2), abs=0.01
    )
    assert loud["crest_factor_db"] == pytest.approx(quiet["crest_factor_db"], abs=0.01)


def test_noise_has_broader_spectrum_than_a_sine(measurements):
    tone = measurements["sine"]["statistics"]
    noise = measurements["noise"]["statistics"]
    assert noise["spectral"]["flatness"]["p50"] > tone["spectral"]["flatness"]["p50"] + 0.1
    assert noise["spectral"]["centroid_hz"]["p50"] > 3000
    assert noise["tonal"]["chroma_entropy_normalized"] > tone["tonal"]["chroma_entropy_normalized"]


def test_dynamic_range_detects_a_tenfold_amplitude_change(measurements):
    dynamics = measurements["dynamic_sine"]["statistics"]["dynamics"]
    assert dynamics["rms_range_db_p95_p05"] == pytest.approx(20, abs=0.02)


def test_tonal_and_timbre_dimensions_and_units(measurements):
    for result in measurements.values():
        stats = result["statistics"]
        assert sum(stats["tonal"]["chroma_distribution_c_first"]) == pytest.approx(1)
        assert len(stats["tonal"]["chroma_distribution_c_first"]) == 12
        assert 0 <= stats["tonal"]["chroma_entropy_normalized"] <= 1
        assert len(stats["spectral"]["mfcc_1_to_12"]["mean"]) == 12
        assert len(stats["spectral"]["mfcc_1_to_12"]["std"]) == 12
        assert len(stats["spectral"]["contrast_db"]) == 7
        assert len(stats["spectral"]["contrast_band_edges_hz"]) == 8
        assert stats["spectral"]["contrast_band_edges_hz"][-1] == 11025
