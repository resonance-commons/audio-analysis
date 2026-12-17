import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import AnalysisError, __version__, analyze
from .audio import MAX_DURATION_SECONDS
from .models import fetch


def write_json(result, output):
    # Serialize before opening anything; disallow NaN/Infinity in the contract.
    content = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if output is None:
        sys.stdout.write(content)
        return
    target = Path(output).expanduser()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=target.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        # Atomic publish with no overwrite, including races and symlink targets.
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Analyse musicale locale → JSON, inspirée d’Echo Nest."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser(
        "fetch-models", help="Télécharger les poids MTG (CC BY-NC-SA 4.0)."
    )
    download.add_argument("--models-dir", type=Path)
    analysis = commands.add_parser("analyze", help="Analyser un fichier ; aucun accès réseau.")
    analysis.add_argument("audio", type=Path)
    analysis.add_argument(
        "-o", "--output", type=Path, help="Nouveau fichier JSON ; stdout par défaut."
    )
    analysis.add_argument("--models-dir", type=Path)
    analysis.add_argument(
        "--signal-only", action="store_true", help="Mesures du signal sans modèles neuronaux."
    )
    analysis.add_argument(
        "--max-duration",
        type=float,
        default=1800,
        help=f"Limite en secondes, 1–{MAX_DURATION_SECONDS} (défaut : 1800).",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch-models":
            root = fetch(args.models_dir)
            print(f"Modèles vérifiés : {root}", file=sys.stderr)
        else:
            if args.output is not None and (args.output.exists() or args.output.is_symlink()):
                raise AnalysisError(
                    f"La sortie existe déjà : {args.output}. Choisissez un nouveau fichier."
                )
            result = analyze(
                args.audio,
                models_dir=args.models_dir,
                signal_only=args.signal_only,
                max_duration=args.max_duration,
            )
            write_json(result, args.output)
    except (AnalysisError, OSError, ValueError, RuntimeError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 2
    return 0
