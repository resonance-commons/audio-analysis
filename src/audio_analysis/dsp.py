"""Signal descriptors; intervals are in seconds in the decoded file's timebase."""

import os

import numpy as np

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")

import essentia.standard as es
import librosa

KEYS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
ENHARMONIC = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}


def rms(samples):
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))


def dbfs(amplitude):
    return float(20 * np.log10(amplitude)) if amplitude > 0 else None


def _distribution(values):
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        return None
    p05, p50, p95 = np.percentile(values, [5, 50, 95])
    return dict(
        mean=float(values.mean()),
        std=float(values.std()),
        p05=float(p05),
        p50=float(p50),
        p95=float(p95),
    )


def _spectral_statistics(low, magnitude, power, chroma, mfcc, sr, hop):
    # Exclude near-silent Hann-windowed frames from spectral/timbre summaries.
    active = librosa.feature.rms(S=magnitude, frame_length=2048)[0] > 1e-5
    if not active.any():
        return {"spectral": None, "tonal": None}
    contrast = librosa.feature.spectral_contrast(S=magnitude, sr=sr)
    spectral = {
        "active_frame_fraction": float(active.mean()),
        "centroid_hz": _distribution(
            librosa.feature.spectral_centroid(S=magnitude, sr=sr)[0, active]
        ),
        "bandwidth_hz": _distribution(
            librosa.feature.spectral_bandwidth(S=magnitude, sr=sr)[0, active]
        ),
        "rolloff_85_hz": _distribution(
            librosa.feature.spectral_rolloff(S=power, sr=sr, roll_percent=0.85)[0, active]
        ),
        "flatness": _distribution(librosa.feature.spectral_flatness(S=power, power=1)[0, active]),
        "zero_crossing_rate": _distribution(
            librosa.feature.zero_crossing_rate(low, frame_length=2048, hop_length=hop)[0, active]
        ),
        "contrast_db": [_distribution(band[active]) for band in contrast],
        "contrast_band_edges_hz": [0, 200, 400, 800, 1600, 3200, 6400, sr / 2],
        "mfcc_1_to_12": {
            "mean": mfcc[1:13, active].mean(axis=1).astype(float).tolist(),
            "std": mfcc[1:13, active].std(axis=1).astype(float).tolist(),
        },
    }
    pitch_energy = chroma[:, active].mean(axis=1).astype(np.float64)
    total = float(pitch_energy.sum())
    tonal = None
    if total > 0:
        distribution = pitch_energy / total
        positive = distribution[distribution > 0]
        tonal = {
            "chroma_distribution_c_first": distribution.tolist(),
            "chroma_entropy_normalized": float(-np.sum(positive * np.log2(positive)) / np.log2(12)),
        }
    return {"spectral": spectral, "tonal": tonal}


def intervals(boundaries, duration, *, cover=False):
    points = np.asarray(boundaries, dtype=float)
    points = np.unique(points[np.isfinite(points) & (points >= 0) & (points < duration)])
    if cover:
        points = np.unique(np.r_[0.0, points, duration])
    elif len(points):
        step = float(np.median(np.diff(points))) if len(points) > 1 else duration - points[-1]
        points = np.r_[points, min(duration, points[-1] + step)]
    return [
        {"start": float(a), "duration": float(b - a), "confidence": None}
        for a, b in zip(points[:-1], points[1:])
        if b > a
    ]


def empty_summary(duration):
    return dict(
        duration=duration,
        tempo=None,
        key=None,
        key_name=None,
        mode=None,
        loudness=None,
        time_signature=None,
        acousticness=None,
        danceability=None,
        energy=None,
        instrumentalness=None,
        liveness=None,
        speechiness=None,
        valence=None,
    )


def signal_analysis(audio):
    y = audio.samples
    duration = audio.duration
    summary = empty_summary(duration)
    amplitude = rms(y)
    peak_amplitude = float(np.max(np.abs(y)))
    summary["loudness"] = dbfs(amplitude)
    step = 11025  # Non-overlapping quarter-second RMS windows at 44.1 kHz.
    envelope = np.asarray([rms(y[i : i + step]) for i in range(0, len(y), step)], dtype=np.float32)
    active_levels = _distribution(20 * np.log10(envelope[envelope > 1e-5]))
    statistics = {
        "dynamics": {
            "crest_factor_db": dbfs(peak_amplitude / amplitude) if amplitude > 0 else None,
            "rms_level_dbfs": active_levels,
            "rms_range_db_p95_p05": active_levels["p95"] - active_levels["p05"]
            if active_levels
            else None,
            "active_rms_window_fraction": float(np.mean(envelope > 1e-5)),
            "rms_window_seconds": 0.25,
        },
        "spectral": None,
        "rhythm": None,
        "tonal": None,
    }
    details = {
        "beats": [],
        "bars": [],
        "tatums": [],
        "sections": [],
        "segments": [],
        "end_of_fade_in": None,
        "start_of_fade_out": None,
        "statistics": statistics,
    }
    diagnostics = {
        "rms_dbfs": dbfs(amplitude),
        "peak_dbfs": dbfs(peak_amplitude),
        "tempo_confidence_raw": None,
        "key_strength_raw": None,
    }
    if amplitude < 1e-5:
        return (
            summary,
            details,
            diagnostics,
            ["Silence ou signal sous -100 dBFS RMS : descripteurs musicaux non estimés."],
        )

    tempo, ticks, confidence, _, _ = es.RhythmExtractor2013(method="multifeature")(y)
    if len(ticks) >= 2 and np.isfinite(tempo) and tempo > 0:
        summary["tempo"] = float(tempo)
        details["beats"] = intervals(ticks, duration)
        diagnostics["tempo_confidence_raw"] = float(confidence)
    key, scale, strength = es.KeyExtractor(profileType="temperley", sampleRate=44100)(y)
    key = ENHARMONIC.get(key, key)
    if key in KEYS and strength > 0:
        summary.update(key=KEYS.index(key), key_name=key, mode=1 if scale == "major" else 0)
        diagnostics["key_strength_raw"] = float(strength)

    sr, hop = 22050, 512
    low = es.Resample(inputSampleRate=44100, outputSampleRate=sr, quality=0)(y)
    magnitude = np.abs(librosa.stft(low, n_fft=2048, hop_length=hop))
    power = magnitude**2
    chroma = librosa.feature.chroma_stft(S=power, sr=sr, n_fft=2048, hop_length=hop)
    mel = librosa.feature.melspectrogram(S=power, sr=sr, n_mels=64)
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(mel), n_mfcc=13)
    statistics.update(_spectral_statistics(low, magnitude, power, chroma, mfcc, sr, hop))
    onset = librosa.onset.onset_strength(S=librosa.power_to_db(mel), sr=sr, hop_length=hop)
    boundaries = librosa.onset.onset_detect(
        onset_envelope=onset, sr=sr, hop_length=hop, units="time"
    )
    ticks = np.unique(ticks[np.isfinite(ticks) & (ticks >= 0) & (ticks < duration)])
    beat_intervals = np.diff(ticks)
    statistics["rhythm"] = {
        "onsets_per_second": float(
            np.count_nonzero((boundaries > 0) & (boundaries < duration)) / duration
        ),
        "beat_interval_seconds": _distribution(beat_intervals),
        "beat_interval_cv": float(beat_intervals.std() / beat_intervals.mean())
        if len(beat_intervals) >= 2
        else None,
        "beat_intervals_used": int(len(beat_intervals)),
    }
    details["segments"] = intervals(boundaries, duration, cover=True)
    for segment in details["segments"]:
        start, end = segment["start"], segment["start"] + segment["duration"]
        first = min(int(start * sr / hop), chroma.shape[1] - 1)
        last = min(max(first + 1, int(np.ceil(end * sr / hop))), chroma.shape[1])
        pitches = chroma[:, first:last].mean(axis=1)
        sample_start, sample_end = int(start * 44100), int(round(end * 44100))
        chunk = y[sample_start:sample_end]
        if rms(chunk) < 1e-5:
            pitches[:] = 0
        maximum = float(pitches.max())
        if maximum > 0:
            pitches /= maximum
        # RMS windows are confined to this segment, including short final windows.
        window = 882  # 20 ms at 44.1 kHz
        levels = np.asarray([rms(chunk[i : i + window]) for i in range(0, len(chunk), window)])
        peak = int(np.argmax(levels))
        segment.update(
            pitches=pitches.astype(float).tolist(),
            timbre=mfcc[1:13, first:last].mean(axis=1).astype(float).tolist(),
            loudness_start=dbfs(float(levels[0])),
            loudness_max=dbfs(float(levels[peak])),
            loudness_max_time=float(peak * window / 44100),
            loudness_end=dbfs(float(levels[-1])),
        )

    # BIC finds distribution changes, with no fixed verse/chorus count or labels.
    stride = round(sr / hop)
    coarse = np.stack(
        [mfcc[:, i : i + stride].mean(axis=1) for i in range(0, mfcc.shape[1], stride)], axis=1
    )
    section_points = []
    if coarse.shape[1] >= 30:
        changes = es.SBic(minLength=5, size1=30, inc1=5, size2=20, inc2=1)(coarse)
        section_points = np.asarray(changes[1:-1]) * stride * hop / sr
    details["sections"] = intervals(section_points, duration, cover=True)
    for section in details["sections"]:
        a = int(section["start"] * 44100)
        b = int(round((section["start"] + section["duration"]) * 44100))
        section["loudness"] = dbfs(rms(y[a:b]))

    fade_in, fade_out = es.FadeDetection(frameRate=4, minLength=3)(envelope)
    for start, end in fade_in:
        if start <= 0.5:
            details["end_of_fade_in"] = min(float(end), duration)
    for start, end in fade_out:
        if end >= duration - 0.5:
            details["start_of_fade_out"] = float(start)
    return summary, details, diagnostics, []
