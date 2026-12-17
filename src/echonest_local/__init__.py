"""Music analysis with explicit units, provenance and unavailable values."""

__version__ = "0.1.0"


class AnalysisError(Exception):
    """An actionable input, decoder or model error."""


def analyze(path, *, models_dir=None, signal_only=False, max_duration=1800):
    """Analyze a local audio file. Never downloads models or sends audio."""
    from .analyzer import analyze as run

    return run(path, models_dir=models_dir, signal_only=signal_only, max_duration=max_duration)
