# Dépendances et modèles

Le code original de ce dépôt est sous [AGPL-3.0-or-later](LICENSE). Cette licence ne remplace pas les conditions des éléments tiers. Le manifeste `src/audio_analysis/models.lock.json` conserve des descriptions, citations et listes de classes issues des métadonnées amont ; elles restent attribuées à leurs auteurs et soumises à leurs conditions d’origine. Les poids optionnels ne sont pas open source et ne sont pas distribués ici.

Les auteurs et notices d’origine restent ceux des projets en lien. Les poids ne sont pas inclus dans ce dépôt ; `fetch-models` les récupère depuis le serveur officiel et vérifie les empreintes du manifeste.

| Composant | Source | Licence annoncée |
| --- | --- | --- |
| Essentia / essentia-tensorflow | [MTG, UPF](https://essentia.upf.edu/licensing_information.html) | AGPLv3 ; offre de licence commerciale distincte |
| Poids MusiCNN, têtes de classification/régression, conversion YAMNet distribués par MTG | [Catalogue](https://essentia.upf.edu/models.html), [LICENSE du serveur](https://essentia.upf.edu/models/LICENSE) | Documentation : CC BY-NC-SA 4.0, usage non commercial ; licence commerciale sur demande |
| MusiCNN d’origine | [Jordi Pons / MTG](https://github.com/jordipons/musicnn) | ISC pour le code d’origine ; consulter les conditions des poids convertis MTG |
| YAMNet d’origine | [Google / TensorFlow](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) | Apache 2.0 ; consulter les conditions de la distribution convertie MTG |
| librosa | [librosa](https://librosa.org/) | ISC |
| NumPy, SciPy | [NumPy](https://numpy.org/), [SciPy](https://scipy.org/) | BSD |
| Numba | [Numba](https://numba.pydata.org/) | BSD |
| SoundFile | [SoundFile](https://python-soundfile.readthedocs.io/) | BSD ; libsndfile sous LGPL |
| requests, platformdirs | [requests](https://requests.readthedocs.io/), [platformdirs](https://platformdirs.readthedocs.io/) | Apache 2.0, MIT |
| FFmpeg externe | [FFmpeg](https://ffmpeg.org/legal.html) | LGPL/GPL selon la compilation installée |

Le fichier `LICENSE` du serveur de modèles contient une incohérence : son intitulé mentionne « NonCommercial-NoDerivatives », alors que son lien juridique et la documentation du catalogue indiquent BY-NC-SA 4.0. Le projet suit l’annonce du catalogue et conserve ce constat ; pour une redistribution ou un usage commercial, il faut faire clarifier les conditions auprès de MTG. Le présent outil local n’efface aucune restriction de ses dépendances.

Les exemples JSON n’incluent pas les enregistrements audio. Leurs sources et attributions figurent dans [examples/README.md](examples/README.md).
