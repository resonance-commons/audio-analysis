# Architecture and ownership

Audio Analysis converts one local audio track into a provenance-aware JSON result. It is an independently versioned component of Resonance Commons. It provides measurements and estimates for downstream indexing or recommendation, not recommendations or verified artist identities.

```mermaid
flowchart TD
    User[CLI or Python caller] --> Analyzer[analyzer.py: orchestration and result contract]
    Analyzer --> Audio[audio.py: bounded local FFmpeg decode]
    Audio --> Signal[Mono float32 at 44,100 Hz]
    Signal --> DSP[dsp.py: rhythm, key, segments, sections, fades]
    Signal --> Models[models.py: resample and pretrained inference]
    Manifest[models.lock.json: pinned artifact metadata] --> Models
    DSP --> Result[Versioned JSON with units and provenance]
    Models --> Result
    Result --> CLI[cli.py: stdout or atomic no-overwrite file]
    Fetch[Explicit fetch-models command] --> Verified[Verified local model files]
    Verified --> Models
```

The diagram describes responsibilities, not a requirement for additional interfaces or services. The Python API returns a dictionary directly; only the CLI serializes and publishes it.

| Boundary | Owner | Main constraints |
| --- | --- | --- |
| Public Python entry point | `src/audio_analysis/__init__.py` | `analyze()` and actionable `AnalysisError` |
| Local media input | `audio.py` | No remote protocols, duration/resource bounds, finite samples, original tags treated as unverified |
| Numerical descriptors | `dsp.py` | Explicit 44.1 kHz timebase, 22.05 kHz spectral path, bounded intervals, spectral/dynamic/rhythmic/tonal statistics, no fabricated confidence |
| Artifacts and neural estimates | `models.py` + `models.lock.json` | Explicit download, SHA-256/size checks, 16 kHz model input, exact preprocessing/tensor/class metadata |
| Result assembly | `analyzer.py` | Schema version, units, provenance, warnings and unavailable fields |
| Terminal and file publication | `cli.py` | JSON-only stdout, errors on stderr, atomic publication without overwriting a target |

Native Essentia/TensorFlow imports have ordering constraints: environment settings must precede native initialization. That is why `dsp.py` has a targeted Ruff import-position exception and `analyzer.py` preserves its local import order. Avoid moving these imports as a cosmetic cleanup.

The [system card](model-card.md) describes model architecture, known failures and validation. [Echo Nest research](echo-nest.md) documents the historical API and differences. These documents are currently in French. [Development rules](development.md) define the contracts changes must preserve.

[Statistics](statistics.md) documents the additional schema 1.1.0 descriptors and optional normalized embedding. Statistics reuse the already computed spectrum, chroma, MFCC, onsets, beats and RMS envelope; they do not create another decoding pipeline or download any model.
