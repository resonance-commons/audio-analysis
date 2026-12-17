# Features for classification and similarity

JSON schema **1.1.0** adds `statistics` and the optional `perceptual.embedding` without removing previous fields. The four statistics groups are available in `--signal-only` mode: they do not require restricted weights or a network connection. The embedding uses the optional MTG weights and retains their separate licensing conditions.

These are measured descriptors, not new genre, mood or quality labels. They complement the original analysis and do not claim equivalence with proprietary Echo Nest scores.

## Signal statistics

| JSON group/field | Meaning and units | Possible use |
| --- | --- | --- |
| `spectral.centroid_hz` | Magnitude-weighted spectral center, Hz | Brightness |
| `spectral.bandwidth_hz` | Second-order magnitude-weighted spectral spread, Hz | Spectral width |
| `spectral.rolloff_85_hz` | Frequency containing 85% of frame power, Hz | High-frequency content |
| `spectral.flatness` | Geometric/arithmetic mean power ratio, approximately 0–1 | Noise-like versus concentrated spectrum; not an acousticness score |
| `spectral.zero_crossing_rate` | Fraction of sample transitions crossing zero, 0–1 | Texture/roughness, affected by sample rate |
| `spectral.contrast_db` | Peak/valley contrast in seven bands, dB using librosa's magnitude-based implementation | Timbre structure |
| `spectral.mfcc_1_to_12` | Mean and population standard deviation of 12 MFCC coefficients, excluding coefficient 0 | Compact timbre description |
| `dynamics.crest_factor_db` | Sample peak/RMS ratio, dB | Transient versus sustained level |
| `dynamics.rms_level_dbfs` | Distribution of quarter-second RMS levels above the activity threshold, dBFS | Level and variation |
| `dynamics.rms_range_db_p95_p05` | Difference between the 95th and 5th percentile RMS levels, dB | Dynamics; **not** EBU R128 LRA or LUFS |
| `rhythm.onsets_per_second` | Detected attacks divided by track duration, s⁻¹ | Rhythmic/event density; not tempo |
| `rhythm.beat_interval_seconds` | Distribution of adjacent detected beat intervals, seconds | Pulsation timing |
| `rhythm.beat_interval_cv` | Population standard deviation divided by mean beat interval | Timing variability; not confidence or danceability |
| `tonal.chroma_distribution_c_first` | 12 normalized mean chroma values in C, C♯, …, B order, sum 1 | Pitch-class distribution |
| `tonal.chroma_entropy_normalized` | Shannon entropy divided by log₂(12), 0–1 | Pitch-class concentration; not key confidence or a validated tonality classifier |

Except for MFCC arrays and scalars listed above, distributions expose `mean`, `std`, `p05`, `p50`, `p95`. Percentiles use NumPy's default linear interpolation; standard deviation is the population value (`ddof=0`). Spectral contrast includes `contrast_band_edges_hz`, from 0 to the 11025 Hz Nyquist frequency.

Spectral features reuse a Hann STFT at **22050 Hz**, frame length **2048**, hop **512**, on the mono downmix. Frames with Hann-windowed RMS at or below **−100 dBFS** are excluded from spectral/timbre summaries. `spectral.active_frame_fraction` records the retained fraction. MFCCs use the existing 64-band mel representation and coefficients 1–12; their scale is not the Echo Nest timbre basis.

Dynamics use original decoded mono **44100 Hz** samples and non-overlapping **0.25 s** RMS windows (the final window can be shorter). Windows at or below −100 dBFS are excluded from the level distribution; `active_rms_window_fraction` records the retained proportion. This avoids treating the log of zero as a finite level. A near-silent input has unavailable spectral/rhythmic/tonal groups; a silent input has null crest and level distribution, and zero active-window fraction. Do not interpret these nulls as numerical zeros.

Rhythm features use the existing onset detector and actual adjacent beat timestamps. `beat_intervals_used` records the sample count. CV is null with fewer than two intervals. A wrong beat grid can still have a low CV; regularity alone does not establish the correct tempo. The complete track duration, including quiet passages, is used for onset density.

## Optional learned embedding

`perceptual.embedding` contains:

```json
{
  "model_id": "effnet",
  "dimensions": 1280,
  "aggregation": "mean_patch_embeddings_then_l2_normalize",
  "values": [0.01, 0.02]
}
```

The abbreviated example omits 1278 values. Real output contains exactly 1280 finite numbers with L2 norm 1. Patches come from the same Discogs-EffNet preprocessing and model already used by the classifiers. The mean of the patch embeddings is normalized once, after aggregation. A zero-norm mean is unavailable (`null`); the entire perceptual block is null in signal-only/near-silent mode.

`model_id` references the corresponding entry in `perceptual.models`, which records the filename, SHA-256 and metadata URL. Compare vectors only when those identities, preprocessing and aggregation match. For unit vectors, their dot product is cosine similarity. Do not interpret individual coordinates as named musical properties or assume that a larger dot product always corresponds to human preference.

## Using the features downstream

For a classifier or similarity baseline, fit feature scaling and any missing-value handling on the **training split only**. Hz, dB, ratios and latent coordinates have different meanings and ranges; concatenating them directly and applying Euclidean distance is not a justified default. Treat key/pitch as circular or categorical, not an ordinary linear integer. Keep missing values distinguishable from valid zeros.

Split evaluation data by artist/recording provenance to avoid leakage from alternate encodings, excerpts or editions of the same track. Compare against a baseline using held-out data and appropriate classification/retrieval metrics before claiming improvement. A personal recommendation system also needs user/context and evaluation of preferences, not just audio descriptors.

The deterministic tests verify frequency, gain, crest factor, spectral spread and RMS variation on synthetic signals. Optional model tests verify dimensions, finiteness and normalization. Neither set establishes genre accuracy, embedding retrieval quality or recommendation quality.
