# Audio Analysis

[![CI](https://github.com/resonance-commons/audio-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/resonance-commons/audio-analysis/actions/workflows/ci.yml)
[![Code: AGPL-3.0-or-later](https://img.shields.io/badge/code-AGPL--3.0--or--later-blue)](LICENSE)

Un outil **fichier audio → JSON**, exécuté sur la machine, et une brique indépendante de [Resonance Commons](https://github.com/resonance-commons). L’objectif est un système de recommandation musicale open source composé de dépôts autonomes. Ce composant possède l’analyse audio ; catalogues, profils utilisateurs et recommandations relèveront d’autres briques.

**English:** Local audio analysis with explicit units, provenance and unavailable values. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and collaboration, [development rules](docs/development.md) for practical SOLID, and [AGENTS.md](AGENTS.md) for AI contributors. Contributions are welcome in English or French.

Le code est sous **AGPL-3.0-or-later**. L’analyse du signal fonctionne sans poids neuronaux. Le mode neuronal optionnel utilise sept modèles préentraînés MTG avec des restrictions **non commerciales**, distinctes de la licence du code : ces poids ne sont pas open source. Leur remplacement reste nécessaire pour un socle de modèles entièrement open source. Ils ne sont pas distribués dans ce dépôt.

L’inventaire des données historiques et les sources figurent dans [docs/echo-nest.md](docs/echo-nest.md). Ce programme est une réimplémentation partielle : il n’utilise pas les modèles propriétaires d’Echo Nest et ne garantit pas leurs scores.

## Utiliser

Depuis ce dossier, avec [uv](https://docs.astral.sh/uv/) et FFmpeg :

```sh
git clone https://github.com/resonance-commons/audio-analysis.git
cd audio-analysis
uv sync --locked
uv run --locked audio-analysis analyze "/chemin/vers/morceau.flac" --signal-only -o analyse.json
```

Python 3.12 est requis. Les wheels Essentia fixés prennent en charge macOS 15+ Apple Silicon, macOS 14+ Intel et Linux x86_64 ; Windows et Linux ARM ne sont pas pris en charge par cet ensemble de dépendances. Installer FFmpeg avec `brew install ffmpeg` sur macOS ou `sudo apt-get install ffmpeg` sur Ubuntu. Le paquet Python se nomme `audio_analysis` et la CLI `audio-analysis`.

Pour activer l’inférence neuronale, consulter les conditions des poids MTG puis les télécharger explicitement :

```sh
uv run --locked audio-analysis fetch-models
uv run --locked audio-analysis analyze "/chemin/vers/morceau.mp3" -o analyse-neuronale.json
```

`fetch-models` télécharge environ **38,4 Mo** de poids une seule fois et vérifie leurs SHA-256. Les analyses suivantes fonctionnent hors ligne et n’envoient aucun audio. Le cache par défaut se trouve dans `~/Library/Caches/audio-analysis` sur macOS ; `--models-dir DOSSIER` permet de choisir un autre emplacement, pour les deux commandes.

WAV, FLAC, MP3, Ogg/Vorbis/Opus, M4A/AAC, AIFF et quelques autres conteneurs gérés par FFmpeg sont acceptés. Une seule piste audio est analysée, la première. Les accès réseau du décodeur sont désactivés. La limite par défaut est de 30 minutes ; `--max-duration 3600` autorise explicitement une piste complète jusqu’à une heure. Les très courts extraits donnent des estimations fragiles. `--max-duration 300` impose une limite plus courte et **rejette** les fichiers trop longs sans les tronquer. Les longs titres demandent davantage de mémoire et de temps de calcul.

Sans `-o`, le JSON est écrit sur stdout. Une sortie existante est refusée, y compris si c’est le fichier d’entrée. `--signal-only` exécute uniquement l’analyse du signal, sans poids neuronaux.

```python
from audio_analysis import analyze

resultat = analyze("morceau.flac", signal_only=True)
print(resultat["audio_summary"])
print(resultat["statistics"])
```

## Résultat

| Données | Production locale |
| --- | --- |
| Durée, tempo, tonalité, mode, niveau sonore | Analyse du signal ; niveau RMS en dBFS, pas LUFS |
| Acoustique, dansabilité, caractère instrumental | Classifieurs appris sur des embeddings Discogs-EffNet |
| Valence, activation émotionnelle | Régression DEAM, échelle d’origine 1–9 et version ramenée à 0–1 |
| Genres et styles | Les 400 styles de Discogs-EffNet, avec scores |
| Tags d’ambiance et instrumentation | Les 50 tags du modèle MusiCNN/MSD, avec scores |
| Musique, parole, chant, applaudissements, acclamations | Détection d’événements YAMNet ; moyenne sur les fenêtres |
| Pulsations, segments, sections, fondus | Détection temporelle ; sections sans étiquettes couplet/refrain |
| Hauteurs et timbre des segments | Chroma de 12 notes et MFCC de 12 dimensions |
| Métadonnées intégrées | Lecture des tags ; identité non vérifiée |
| Statistiques spectrales, dynamiques, rythmiques et tonales | Calcul local, disponible en mode `--signal-only` ; voir [les descripteurs](docs/statistics.md) |
| Embedding audio pour la similarité | Optionnel : vecteur Discogs-EffNet de 1280 dimensions normalisé L2 ; même modèle et prétraitement requis pour comparer des pistes |

`audio_summary` utilise des noms familiers d’Echo Nest. Les champs `energy`, `speechiness`, `liveness` et `time_signature` restent **null**, avec une explication dans `unavailable`. `bars` et `tatums` restent vides faute d’estimateur validé. L’activation DEAM n’est pas renommée « énergie » ; des applaudissements ne prouvent pas une captation live. Les données de catalogue, biographies, popularité, recommandations et identités acoustiques ne sont pas déduites du fichier.

Les méthodes et unités figurent dans `provenance`. `confidence: null` signifie qu’aucune probabilité de confiance calibrée n’est disponible. Les scores bruts du détecteur de pulsation et de tonalité se trouvent dans `diagnostics`. Les coefficients de timbre ne sont **pas** dans la base propriétaire d’Echo Nest. Un silence ne reçoit pas de tonalité, de tempo ou de prédiction perceptive arbitraire.

Le schéma JSON **1.1.0** ajoute `statistics` et, en mode neuronal, `perceptual.embedding`. Il conserve les champs précédents. Les distributions résument moyenne, écart-type et quantiles ; les niveaux restent en dBFS, pas LUFS. Ces caractéristiques peuvent alimenter une classification ou une recherche de similarité ; elles ne constituent pas à elles seules un système de recommandation personnalisé.

Les [exemples JSON](examples/) proviennent d’enregistrements réels de trompette, de parole et de Brahms. Voir [la fiche du modèle](docs/model-card.md) pour l’architecture, la validation et les limites.

## Contribuer

- [CONTRIBUTING.md](CONTRIBUTING.md) : installation, premiers pas, coordination, PR et revues.
- [Règles de développement](docs/development.md) : **SOLID**, simplicité, contrats, tests, preuves numériques et licences.
- [Architecture](docs/architecture.md) : responsabilités du décodage, du signal, des modèles, de l’orchestration et de la CLI.
- [AGENTS.md](AGENTS.md) : instructions spécifiques aux **IAs**, collaboration sûre, vérification et compte rendu.
- [Gouvernance](GOVERNANCE.md), [code de conduite](CODE_OF_CONDUCT.md) et [politique de sécurité](SECURITY.md).

Chaque composant possède son dépôt, son contrat public, ses tests et ses versions. Ce dépôt ne doit pas dépendre de la présence de dépôts voisins. Les discussions et contributions sont bienvenues en français ou en anglais ; les guides de développement partagés sont en anglais.

## Vérifier

```sh
uv sync --locked --dev
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not models'
uv build --wheel
```

Pour les changements affectant les modèles, après consultation de leur licence :

```sh
uv run --locked audio-analysis fetch-models
uv run --locked pytest -q
```

Les tests vérifient le tempo et la tonalité d’un signal connu, la validité temporelle des intervalles, le silence, les limites de durée, les erreurs d’entrée, l’absence de réseau en analyse, l’intégrité des modèles et la protection des sorties. Le test marqué `models` exécute les vrais réseaux sur un extrait d’une seconde.

La CI cible Linux x86_64 et macOS pour le lint, le formatage, les tests sans téléchargement de modèles et la construction du paquet. Le test neuronal est optionnel, via un lancement manuel du workflow. Les dépendances numériques sont fixées et `uv.lock` verrouille l’environnement. Le premier appel à librosa peut compiler ses routines Numba et prendre plus de temps. Une CI verte ne prouve pas la précision générale des modèles.

## Licences des dépendances et poids

Le code de ce dépôt est sous [AGPL-3.0-or-later](LICENSE), copyright © 2026 Resonance Commons contributors. Les contributions sont soumises à cette même licence ; les composants tiers conservent leurs propres conditions.

Les poids MTG sont distribués pour un usage **non commercial**, sous CC BY-NC-SA 4.0 selon la documentation officielle. Une licence commerciale est proposée par MTG. Essentia est sous AGPLv3, avec une offre de licence commerciale distincte. Ces contraintes comptent avant une intégration ou une redistribution commerciale. Les informations et liens exacts sont dans [THIRD_PARTY.md](THIRD_PARTY.md).
