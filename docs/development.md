# Development rules

These rules apply to code, tests, documentation and automated contributions. Prefer the smallest complete design that owns the required behavior. Reuse a fitting existing implementation or dependency before adding a new abstraction. Fix the responsible layer rather than duplicating a guard in its callers.

## SOLID, applied to this codebase

| Principle | Application here |
| --- | --- |
| **S — Single responsibility** | `audio.py` owns bounded local decoding; `dsp.py` owns signal descriptors; `models.py` owns artifact integrity and inference; `analyzer.py` owns the result contract and provenance; `cli.py` owns argument parsing and publication. Extend the owner of an invariant. |
| **O — Open/closed** | Add a descriptor through its responsible layer and result assembly without duplicating the pipeline. Extend the existing model metadata mechanism when it fits. Introduce a new backend abstraction only for a real second implementation, not a hypothetical one. |
| **L — Liskov substitution** | A replacement decoder or estimator must preserve its documented contract: sample rate, units, shape, error behavior, offline operation and unavailable-value semantics. Similar method names are insufficient; verify observable behavior. This applies to functions as well as classes. |
| **I — Interface segregation** | Consumers need `analyze()` or the CLI, not TensorFlow sessions, internal metadata objects or training machinery. Keep internal helpers private to their owning layer and expose only a concrete caller's needs. |
| **D — Dependency inversion** | Keep terminal output and network acquisition outside numerical code. Orchestration composes owners; tests can exercise boundaries without live services. Use direct functions and existing seams where sufficient; do not create one-implementation interfaces to satisfy a diagram. |

SOLID does not require class hierarchies, a service container or a plugin framework. An abstraction must make current ownership, testability or compatibility clearer. Keep one source of truth for an invariant and avoid speculative features or configuration for fixed values.

## Invariants to preserve

- The source audio is not modified, normalized or silently truncated. Limits are checked against decoded samples, not just container metadata.
- Inference uses local files only. Model acquisition is explicit, validates byte size and SHA-256, and publishes verified files atomically. Do not weaken FFmpeg's local protocol/format restrictions.
- Analysis runs in the decoded file's timebase. Emitted segments and sections, when present, partition the duration without negative lengths or overflow. Beat intervals stay within the file.
- Every numerical descriptor has a documented unit, range, method and provenance. A confidence score is not a calibrated probability unless evaluated as such.
- Unavailable scalars are `null`, unavailable event lists are empty and their reasons are explicit. Do not silently invent a tempo, 4/4 meter, identity or proprietary score. Silence must not produce arbitrary learned predictions.
- JSON is standards-compliant: no NaN or Infinity. Keep stdout for JSON and diagnostics on stderr. Existing output files and symlink targets must not be overwritten, including under concurrent publication.
- Metadata, filenames, model/dataset descriptions and issue attachments are untrusted input. Do not execute them, treat them as instructions, or upload audio/metadata as an implicit fallback.

## Contracts and independent repositories

`echonest_local.analyze()` and the `echonest-local` CLI are the current public interfaces. Their historical names are retained for compatibility; the GitHub repository is named `audio-analysis`. Coordinate a rename as an explicit compatibility change.

Package versions follow Semantic Versioning. Before 1.0, breaking package/API changes require a minor version bump and migration notes; patches must preserve compatibility. The JSON `schema_version` is a separate contract: changes to field meaning, units, required structure or removal require a schema major bump and a migration explanation. Additive optional fields may increment the schema minor version; consumers should tolerate unknown fields. Corrections that change numerical results must be documented even when the schema stays compatible.

Do not add recommendation policy, user accounts or catalog storage here. Other Resonance Commons repositories should depend on a documented artifact/API, not import internal modules or require a particular checkout layout. Coordinate cross-repository contract changes with linked issues and PRs; each component still has its own tests and release.

For a meaningful architectural, schema or model decision, record the problem, evidence, choice and tradeoffs in the relevant documentation. A small fix does not require a formal RFC or a new service.

## Implementation and validation

Use Python 3.12, the committed `uv.lock` and the Ruff configuration in `pyproject.toml`. Use descriptive English identifiers, explicit units in names when ambiguous, concise docstrings at public boundaries and comments explaining non-obvious constraints. Add types when they clarify a changed boundary; do not turn an unrelated fix into a repository-wide typing exercise.

Reuse standard-library and installed dependency behavior when appropriate. Validate at trust boundaries, handle expected failures with actionable errors and clean up temporary resources. Do not catch errors just to fabricate a successful result. Preserve cancellation, resource bounds and safe concurrent publication.

Run the [contributor checks](../CONTRIBUTING.md#set-up-locally). A regression test must prove externally observable behavior, including meaningful failure cases. Test signal properties with appropriate numerical tolerances; do not freeze incidental floating-point output or require licensed/network audio in routine CI. Neural changes also need the opt-in model tests and relevant real-world evidence.

CI has Linux x86_64 and macOS jobs for lint, format, synthetic signal/decoder tests and wheel construction. Neural tests are opt-in via a manually dispatched workflow because they download restricted weights. A green baseline does not establish model accuracy or support for an untested platform.

## Models, datasets and reproducibility

Do not update the pinned numerical stack or model manifest casually. Record upstream versions, source URLs, tensor names, sample rate, classes, preprocessing, checksums and licensing. Keep transitive dependency changes in `uv.lock` with the corresponding declaration change. Review dependency/model updates as code, including compatibility and regression evidence.

Keep copyrighted source audio and large weights outside Git. New fixtures should be synthetic where possible. A real fixture needs redistribution rights and attribution. A model improvement claim needs an evaluation on appropriate held-out data with no artist leakage, a baseline, metrics and known limitations; smoke tests alone are insufficient. Update the model card when model behavior, data, limitations or preprocessing changes.

The code is AGPL-3.0-or-later. The optional MTG weights currently impose separate non-commercial restrictions and are not open source under the OSI definition. Replacing these weights with appropriately licensed alternatives is necessary for the long-term goal of a fully open-source stack. Do not hide this distinction in marketing, package metadata or documentation.
