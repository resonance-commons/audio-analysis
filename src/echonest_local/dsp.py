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
    summary["loudness"] = dbfs(amplitude)
    details = {
        "beats": [],
        "bars": [],
        "tatums": [],
        "sections": [],
        "segments": [],
        "end_of_fade_in": None,
        "start_of_fade_out": None,
    }
    diagnostics = {
        "rms_dbfs": dbfs(amplitude),
        "peak_dbfs": dbfs(float(np.max(np.abs(y)))),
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
    power = np.abs(librosa.stft(low, n_fft=2048, hop_length=hop)) ** 2
    chroma = librosa.feature.chroma_stft(S=power, sr=sr, n_fft=2048, hop_length=hop)
    mel = librosa.feature.melspectrogram(S=power, sr=sr, n_mels=64)
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(mel), n_mfcc=13)
    onset = librosa.onset.onset_strength(S=librosa.power_to_db(mel), sr=sr, hop_length=hop)
    boundaries = librosa.onset.onset_detect(
        onset_envelope=onset, sr=sr, hop_length=hop, units="time"
    )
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

    step = 11025
    envelope = np.asarray([rms(y[i : i + step]) for i in range(0, len(y), step)], dtype=np.float32)
    fade_in, fade_out = es.FadeDetection(frameRate=4, minLength=3)(envelope)
    for start, end in fade_in:
        if start <= 0.5:
            details["end_of_fade_in"] = min(float(end), duration)
    for start, end in fade_out:
        if end >= duration - 0.5:
            details["start_of_fade_out"] = float(start)
    return summary, details, diagnostics, []
