"""Own the boundary between measured, inferred and unavailable information."""

import platform

from . import __version__
from .audio import decode
from .models import predict, verified_paths

UNAVAILABLE = {
    "energy": "No calibrated Echo Nest energy model. See perceptual.scores.arousal for DEAM arousal, a different construct.",
    "speechiness": "YAMNet speech_presence detects speech; it is not the Echo Nest speechiness score.",
    "liveness": "Applause/cheering presence does not establish a live recording.",
    "time_signature": "No validated meter/downbeat estimator is included; no 4/4 default.",
    "bars": "Requires meter and downbeat estimation.",
    "tatums": "No independent metrical subdivision estimator is included.",
    "catalog": "Artist identity, biographies, popularity, familiarity, locations, similar artists and recommendations require an external catalog.",
    "fingerprints": "SHA-256 identifies exact bytes only; it is not Echoprint/ENMFP or acoustic identification.",
}


def analyze(path, *, models_dir=None, signal_only=False, max_duration=1800):
    paths = None if signal_only else verified_paths(models_dir)
    # Configure TensorFlow through dsp before importing the native package.
    # isort: off
    from .dsp import signal_analysis
    import essentia
    # isort: on

    with decode(path, max_duration) as audio:
        summary, detail, diagnostics, notices = signal_analysis(audio)
        silent = any("Silence" in notice for notice in notices)
        perceptual = None if signal_only or silent else predict(audio.samples, paths)
        if perceptual:
            for name in ("acousticness", "danceability", "instrumentalness", "valence"):
                summary[name] = perceptual["scores"][name]
            events = perceptual["audio_events"]
            if events["speech_presence"] > 0.9 and events["music_presence"] < 0.1:
                notices.append(
                    "Parole dominante et musique peu détectée : les descripteurs musicaux peuvent être hors domaine."
                )
        unavailable = dict(UNAVAILABLE)
        if perceptual is None:
            for name in ("acousticness", "danceability", "instrumentalness", "valence"):
                unavailable[name] = (
                    "Signal-only mode or near-silent input; no learned estimate produced."
                )
        return {
            "schema_version": "1.0.0",
            "analyzer": {
                "name": "echonest-local",
                "version": __version__,
                "essentia": essentia.__version__,
                "python": platform.python_version(),
                "echo_nest_equivalent": False,
            },
            "source": audio.source,
            "analysis": {
                "sample_rate": 44100,
                "channels": 1,
                "num_samples": len(audio.samples),
                "normalization": "none",
                "channel_mix": "FFmpeg mono downmix",
            },
            "audio_summary": summary,
            **detail,
            "diagnostics": diagnostics,
            "perceptual": perceptual,
            "provenance": {
                "tempo_and_beats": "Essentia RhythmExtractor2013 multifeature, 40–208 BPM; octave ambiguities possible",
                "key_and_mode": "Essentia KeyExtractor temperley; C=0..B=11; minor=0, major=1",
                "loudness": "Unweighted RMS dBFS of mono downmix; not LUFS, not the original Echo Nest loudness model",
                "segments": "librosa onset boundaries; pitches are max-normalized C-first chroma; timbre is MFCC 1..12, NOT the Echo Nest timbre basis",
                "sections": "Essentia SBic on approximately 1-second MFCC means; statistical changes, no verse/chorus labels",
                "fades": "Essentia FadeDetection on 4 Hz RMS; null if no edge fade detected",
                "confidence": "Interval confidence is null; raw tracker confidence and key strength are diagnostic scores, not probabilities",
            },
            "unavailable": unavailable,
            "warnings": audio.warnings + notices,
        }
