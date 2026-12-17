# Contributing

Welcome to **Resonance Commons / Audio Analysis**. This repository owns the local audio-to-JSON building block of an open-source music recommendation system. Catalogs, user profiles, retrieval and recommendation services belong in independent repositories when they are implemented.

Start with the [README](README.md), [development rules](docs/development.md), [architecture](docs/architecture.md), [governance](GOVERNANCE.md) and [code of conduct](CODE_OF_CONDUCT.md). AI-assisted contributors must also follow [AGENTS.md](AGENTS.md). Everyone remains responsible for the code they submit, regardless of the tools used.

## First contribution

Documentation fixes, reproducible bug reports, decoder edge cases, accessibility of explanations and tests based on small synthetic signals are useful contributions. You do not need permission for an ordinary fix. For a substantial feature, public contract change, model/dataset addition or license change, open an issue early to agree on scope and avoid conflicting work.

Issues and PRs can be written in English or French. Prefer English for new code identifiers, docstrings and shared development documentation. Existing French user-facing messages and research notes do not need a translation-only rewrite.

## Set up locally

Install [uv](https://docs.astral.sh/uv/) and FFmpeg, then fork and clone the repository:

```sh
git clone https://github.com/YOUR-USERNAME/audio-analysis.git
cd audio-analysis
git remote add upstream https://github.com/resonance-commons/audio-analysis.git
uv sync --locked --dev
```

Use Python 3.12 as recorded in `.python-version`. On macOS install FFmpeg with `brew install ffmpeg`; on Ubuntu use `sudo apt-get install ffmpeg`. The pinned Essentia wheels support macOS 15+ Apple Silicon, macOS 14+ Intel and Linux x86_64. Other platforms, including Windows and Linux ARM, are not currently supported by this dependency set.

Run the same baseline checks as CI:

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not models'
uv build --wheel
```

The baseline suite uses synthetic audio and makes no model download. Package installation still requires network access unless its dependencies are cached. To fix formatting, run `uv run --locked ruff format .` and inspect the diff; do not mix unrelated formatting with a functional fix.

For a change to neural inference, model loading, resampling or the model manifest, also run:

```sh
uv run --locked audio-analysis fetch-models
uv run --locked pytest -q
```

Downloading the optional MTG weights is a separate, explicit step subject to their non-commercial license. Do not commit weights. Without them, `--signal-only` remains usable. Describe any checks you could not run and why. Runtime inference must remain offline.

## Coordinate work

1. Link the issue in your PR and leave a brief comment describing the part you are working on. An issue is not an exclusive reservation; coordinate with existing contributors before duplicating work.
2. Use one branch or worktree per task. Keep PRs focused on a coherent change and list dependencies on other PRs or repositories.
3. Agree on shared JSON/API semantics before implementing both sides. Each repository must build and test without a sibling checkout; consume explicit released versions or documented contracts.
4. Avoid editing the same file concurrently without coordination. Do not overwrite another contributor's work, rewrite a shared branch, or force-push `main`.
5. Keep a branch current with `main` and resolve conflicts in your own branch. Address review comments or explain the technical reason for an alternative.

## What belongs in a PR

Explain the problem, resulting behavior and relevant validation. Include a regression test for a bug or a measurable behavioral change, rather than a test that restates the implementation. For a numerical/model change, include provenance, affected units or output semantics, evidence on suitable audio, known regressions and licensing information. Three successful example runs do not establish general model accuracy.

Keep secrets, private paths, access tokens, personal listening histories and unlicensed recordings out of issues, logs, fixtures and commits. Prefer generated fixtures; use a real excerpt only when necessary, with its origin, license, permission to redistribute and expected behavior recorded. See [SECURITY.md](SECURITY.md) for private vulnerability reports.

If AI assistance materially contributed code or analysis, describe its role and the checks you personally verified in the PR. Do not publish private prompts or credentials. Review every generated change; a tool's confident explanation is not test evidence.

## Review, merge and release

CI checks and resolved review discussions are required. A contributor's PR needs maintainer review. During the initial single-maintainer phase, the maintainer may merge their own PR after CI and an explicit self-review; approval enforcement can increase when there is another active reviewer. See [GOVERNANCE.md](GOVERNANCE.md) for decision-making and maintainership.

Commits should have short, descriptive subjects; Conventional Commits are welcome but not required. PRs are squash-merged, so the PR title should describe the final result. A maintainer handles release tags and notes after validation. A merge does not automatically publish a package or a release.

## Contribution license

Unless explicitly stated otherwise in a file, contributions are submitted under **AGPL-3.0-or-later**, the repository's [license](LICENSE). Only submit work you have the right to contribute. Third-party code, models, metadata and audio retain their own licenses; identify them in [THIRD_PARTY.md](THIRD_PARTY.md). A non-commercial weight license must never be described as an open-source license. No copyright assignment is required.
