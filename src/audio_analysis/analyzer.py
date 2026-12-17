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
            "schema_version": "1.1.0",
            "analyzer": {
                "name": "audio-analysis",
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
                "statistics": {
                    "spectral": "librosa Hann STFT, 2048 samples / 512 hop at 22050 Hz; frames with windowed RMS above -100 dBFS; distributions report population std and p05/p50/p95; rolloff uses 85% power; contrast uses magnitude",
                    "dynamics": "Mono 44100 Hz samples; sample peak/RMS crest; non-overlapping 0.25 s RMS windows above -100 dBFS (last window may be shorter); p95-p05 range is not EBU R128 LRA or LUFS",
                    "rhythm": "Detected onsets per second and observed beat intervals; coefficient of variation is std/mean, not confidence or a calibrated danceability score",
                    "tonal": "Mean active-frame C-first chroma normalized to sum 1; Shannon entropy divided by log2(12); concentration is not key confidence",
                    "embedding": "Optional Discogs-EffNet 1280-dimensional mean-patch embedding, L2 normalized; compare only with the same model hash/preprocessing/aggregation; zero-norm vectors are null; similarity quality is not yet benchmarked",
                },
            },
            "unavailable": unavailable,
            "warnings": audio.warnings + notices,
        }
