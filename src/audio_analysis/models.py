"""Pinned MTG models. Downloads are explicit; analysis is always offline."""

import hashlib
import json
import os
import tempfile
from importlib.resources import files
from pathlib import Path

import numpy as np
from platformdirs import user_cache_path

from . import AnalysisError
from .audio import file_hash


def manifest():
    return json.loads(files("audio_analysis").joinpath("models.lock.json").read_text())


def model_directory(directory=None):
    return Path(directory).expanduser() if directory else user_cache_path("audio-analysis")


def verified_paths(directory=None):
    root = model_directory(directory)
    paths = {}
    for key, spec in manifest()["models"].items():
        path = root / spec["filename"]
        if not path.is_file() or file_hash(path) != spec["sha256"]:
            raise AnalysisError(
                f"Modèle absent ou corrompu : {path}. "
                "Exécutez audio-analysis fetch-models avec le même --models-dir."
            )
        paths[key] = str(path)
    return paths


def fetch(directory=None):
    import requests

    root = model_directory(directory)
    root.mkdir(parents=True, exist_ok=True)
    for spec in manifest()["models"].values():
        path = root / spec["filename"]
        if path.is_file() and file_hash(path) == spec["sha256"]:
            continue
        temporary = None
        try:
            with requests.get(spec["url"], stream=True, timeout=(10, 60)) as response:
                response.raise_for_status()
                digest = hashlib.sha256()
                total = 0
                with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
                    temporary = Path(stream.name)
                    for block in response.iter_content(1024 * 1024):
                        total += len(block)
                        if total > spec["bytes"]:
                            raise AnalysisError(f"Taille inattendue : {spec['filename']}")
                        digest.update(block)
                        stream.write(block)
                if total != spec["bytes"] or digest.hexdigest() != spec["sha256"]:
                    raise AnalysisError(f"SHA-256 incorrect : {spec['filename']}")
                os.replace(temporary, path)
        except requests.RequestException as exc:
            raise AnalysisError(f"Téléchargement impossible : {spec['url']} : {exc}") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return root


def _mean_predictions(values, dimensions):
    values = np.asarray(values)
    if values.ndim != 2 or values.shape[0] == 0 or values.shape[1] != dimensions:
        raise AnalysisError(f"Dimensions inattendues en sortie du modèle : {values.shape}")
    if not np.isfinite(values).all():
        raise AnalysisError("Le modèle a produit des valeurs non finies.")
    return values.mean(axis=0)


def predict(samples, paths):
    # Must precede the first Essentia/TensorFlow import in this process.
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
    import essentia.standard as es

    specs = manifest()["models"]
    audio = es.Resample(inputSampleRate=44100, outputSampleRate=16000, quality=0)(samples)
    # Repeat final feature frames, including for clips shorter than one 3 s patch.
    options = dict(graphFilename=paths["musicnn"], lastPatchMode="repeat", batchSize=16)
    embeddings = es.TensorflowPredictMusiCNN(**options, output="model/dense/BiasAdd")(audio)
    # Use the official batch-one graph: bounded memory and support for a
    # single patch without relying on fixed-batch padding for short clips.
    effnet_options = dict(
        graphFilename=paths["effnet"], batchSize=1, lastPatchMode="repeat", lastBatchMode="same"
    )
    effnet_embeddings = es.TensorflowPredictEffnetDiscogs(
        **effnet_options, output="PartitionedCall:1"
    )(audio)
    mean_embedding = _mean_predictions(effnet_embeddings, 1280).astype(np.float64)
    embedding_norm = float(np.linalg.norm(mean_embedding))
    embedding = None
    if embedding_norm > 0:
        embedding = {
            "model_id": "effnet",
            "dimensions": 1280,
            "aggregation": "mean_patch_embeddings_then_l2_normalize",
            "values": (mean_embedding / embedding_norm).tolist(),
        }
    scores = {}
    for key, label in (
        ("acoustic", "acoustic"),
        ("danceability", "danceable"),
        ("voice", "instrumental"),
    ):
        labels = specs[key]["metadata"]["classes"]
        values = es.TensorflowPredict2D(graphFilename=paths[key], output="model/Softmax")(
            effnet_embeddings
        )
        scores[
            {
                "acoustic": "acousticness",
                "danceability": "danceability",
                "voice": "instrumentalness",
            }[key]
        ] = float(_mean_predictions(values, len(labels))[labels.index(label)])
    emotion = es.TensorflowPredict2D(graphFilename=paths["emotion"], output="model/Identity")(
        embeddings
    )
    labels = specs["emotion"]["metadata"]["classes"]
    raw_emotion = _mean_predictions(emotion, len(labels))
    for name in ("valence", "arousal"):
        # DEAM regressors predict a 1–9 human annotation scale, not probabilities.
        scores[name] = float(np.clip((raw_emotion[labels.index(name)] - 1) / 8, 0, 1))
    tags = es.TensorflowPredictMusiCNN(**options, output="model/Sigmoid")(audio)
    labels = specs["musicnn"]["metadata"]["classes"]
    tag_scores = _mean_predictions(tags, len(labels))
    genres = es.TensorflowPredictEffnetDiscogs(**effnet_options, output="PartitionedCall:0")(audio)
    genre_labels = specs["effnet"]["metadata"]["classes"]
    genre_scores = _mean_predictions(genres, len(genre_labels))
    events = es.TensorflowPredictVGGish(
        graphFilename=paths["yamnet"],
        input="melspectrogram",
        output="activations",
        patchHopSize=48,
        lastPatchMode="repeat",
        batchSize=16,
    )(audio)
    event_labels = specs["yamnet"]["metadata"]["classes"]
    events = _mean_predictions(events, len(event_labels))
    presence = {
        name: float(events[event_labels.index(label)])
        for name, label in (
            ("music_presence", "Music"),
            ("speech_presence", "Speech"),
            ("singing_presence", "Singing"),
            ("applause_presence", "Applause"),
            ("cheering_presence", "Cheering"),
        )
    }
    return {
        "scores": scores,
        "embedding": embedding,
        "audio_events": presence,
        "tags": sorted(
            ({"tag": label, "score": float(value)} for label, value in zip(labels, tag_scores)),
            key=lambda item: item["score"],
            reverse=True,
        ),
        "genres": sorted(
            (
                {"style": label, "score": float(value)}
                for label, value in zip(genre_labels, genre_scores)
            ),
            key=lambda item: item["score"],
            reverse=True,
        ),
        "emotion_raw_1_9": dict(
            zip(specs["emotion"]["metadata"]["classes"], map(float, raw_emotion))
        ),
        "aggregation": "arithmetic_mean_of_overlapping_patches; final_feature_frames_repeated",
        "musicnn_patches": int(len(embeddings)),
        "effnet_patches": int(len(effnet_embeddings)),
        "score_semantics": "classifier_outputs_not_calibrated_probabilities; DEAM_linearly_scaled_and_clipped",
        "models": {
            key: {
                "filename": spec["filename"],
                "sha256": spec["sha256"],
                "metadata_url": spec["metadata_url"],
            }
            for key, spec in specs.items()
        },
        "weights_license": "CC-BY-NC-SA-4.0 (non-commercial; commercial license available from MTG)",
    }
