"""One bounded local decoding path for every supported input format."""

import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from . import AnalysisError

SAMPLE_RATE = 44100
MAX_DURATION_SECONDS = 3600
FORMATS = "wav,flac,mp3,mov,ogg,aac,aiff,matroska,webm,ape,wv"


@dataclass
class Audio:
    samples: np.ndarray
    duration: float
    source: dict
    warnings: list[str]


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _run(command, timeout):
    try:
        result = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise AnalysisError("Décodage trop long ; essayez un fichier plus court.") from exc
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace")[-1500:].strip()
        raise AnalysisError(f"Fichier audio illisible : {detail}")
    return result.stdout


@contextmanager
def decode(path, max_duration):
    if not math.isfinite(max_duration) or not 1 <= max_duration <= MAX_DURATION_SECONDS:
        raise AnalysisError(
            f"La durée maximale doit être comprise entre 1 et {MAX_DURATION_SECONDS} secondes."
        )
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise AnalysisError(f"Fichier introuvable : {path}")
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise AnalysisError(f"{command} manque. Installez FFmpeg (brew install ffmpeg).")
    common = ["-v", "error", "-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS]
    probe = json.loads(
        _run(
            [
                "ffprobe",
                *common,
                "-select_streams",
                "a:0",
                "-show_entries",
                "format=duration:format_tags=title,artist,album,genre,date:stream=codec_name,sample_rate,channels",
                "-of",
                "json",
                str(path),
            ],
            30,
        )
    )
    streams = probe.get("streams", [])
    if not streams:
        raise AnalysisError("Ce fichier ne contient aucune piste audio.")
    reported = probe.get("format", {}).get("duration")
    if reported is not None and float(reported) > max_duration + 0.1:
        raise AnalysisError(f"La piste dépasse la limite de {max_duration:g} secondes.")
    # Bound decoded output too: container duration metadata is not authoritative.
    with tempfile.TemporaryDirectory(prefix="audio-analysis-") as directory:
        target = Path(directory) / "decoded.wav"
        _run(
            [
                "ffmpeg",
                "-nostdin",
                *common,
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-vn",
                "-sn",
                "-dn",
                "-t",
                str(max_duration + 1),
                "-ac",
                "1",
                "-ar",
                str(SAMPLE_RATE),
                "-c:a",
                "pcm_f32le",
                str(target),
            ],
            120,
        )
        info = sf.info(target)
        if info.frames > round(max_duration * SAMPLE_RATE):
            raise AnalysisError(f"La piste décodée dépasse {max_duration:g} secondes.")
        samples, _ = sf.read(target, dtype="float32")
        if len(samples) < SAMPLE_RATE:
            raise AnalysisError("Il faut au moins une seconde d’audio.")
        if not np.isfinite(samples).all():
            raise AnalysisError("Le signal contient des échantillons non finis.")
        notices = []
        if len(samples) < 10 * SAMPLE_RATE:
            notices.append(
                "Piste de moins de 10 s : estimations rythmiques et perceptives fragiles."
            )
        if np.max(np.abs(samples)) > 1:
            notices.append(
                "Des échantillons dépassent 0 dBFS ; ils sont conservés sans normalisation."
            )
        yield Audio(
            samples=samples,
            duration=len(samples) / SAMPLE_RATE,
            source={
                "filename": path.name,
                "sha256": file_hash(path),
                "codec": streams[0].get("codec_name"),
                "sample_rate": int(streams[0]["sample_rate"]),
                "channels": streams[0].get("channels"),
                "tags": probe.get("format", {}).get("tags", {}),
                "tags_provenance": "embedded_metadata_not_verified",
            },
            warnings=notices,
        )
