# Fiche du système Audio Analysis 0.1.0

## Usage et architecture

Entrée : une piste audio locale d’au moins une seconde, limitée par défaut à 1800 secondes ; une limite explicite jusqu’à 3600 secondes permet de traiter les longs enregistrements complets. La borne de décodage reste contrôlée et les fichiers plus longs sont rejetés sans troncature. Le traitement en mémoire nécessite davantage de ressources pour ces titres. Sortie : un JSON versionné contenant mesures, estimations, méthodes, unités, avertissements et champs indisponibles. Usage prévu : exploration et indexation musicale locale. Aucune identité d’artiste n’est inférée.

Ce système assemble des modèles préentraînés et des algorithmes de traitement du signal. Il n’entraîne pas de nouvelles têtes à partir de cibles Echo Nest : aucun corpus audio annoté par ce service n’a été fourni. Ce choix évite de présenter des règles manuelles comme un modèle entraîné.

```text
fichier local
  → FFmpeg → mono float32, 44 100 Hz, sans normalisation
    ├─ rythme / tonalité / niveau / fondus
    ├─ STFT → chroma et MFCC → segments et sections
    └─ rééchantillonnage 16 000 Hz
       ├─ Discogs-EffNet → 400 styles + 3 têtes perceptives
       ├─ MusiCNN → 50 tags + régression DEAM
       └─ YAMNet → musique, parole, chant, applaudissements, acclamations
```

| Modèle | Sortie employée | Entraînement / domaine annoncé par MTG |
| --- | --- | --- |
| `discogs-effnet-bs1-1` | 1280 dimensions et 400 styles | Annotations de styles Discogs |
| `mood_acoustic-discogs-effnet-1` | Classe `acoustic` | Classification acoustique/non acoustique |
| `danceability-discogs-effnet-1` | Classe `danceable` | Classification dansable/non dansable |
| `voice_instrumental-discogs-effnet-1` | Classe `instrumental` | Classification instrumental/voix |
| `msd-musicnn-1` | 200 dimensions et 50 tags | Million Song Dataset / tags musicaux |
| `deam-msd-musicnn-2` | Valence et activation, échelle 1–9 | DEAM, 1802 chansons selon la métadonnée officielle |
| `audioset-yamnet-1` | Cinq classes sélectionnées parmi 521 | AudioSet, événements audio généraux |

Les métadonnées et SHA-256 des poids sont embarqués dans le manifeste. Les scores sont moyennés sur les fenêtres ; les trames finales incomplètes sont répétées pour compléter le dernier patch. Le graphe Discogs-EffNet officiel à batch de taille 1 est utilisé pour prendre en charge les extraits très courts avec une mémoire bornée. La valence et l’activation sont ramenées de 1–9 à 0–1 par `(x − 1) / 8`, puis bornées ; les valeurs de régression originales restent accessibles.

Les sorties de classification ne sont pas des probabilités calibrées sur la bibliothèque de l’utilisateur. Leur valeur moyenne ne représente pas nécessairement la proportion de secondes contenant un événement. Les styles et tags ne sont pas exclusifs ; leurs scores ne somment pas à 1.

Le schéma JSON 1.1.0 ajoute des [statistiques de classification](statistics.md) calculées sans poids neuronaux : distributions spectrales et MFCC, dynamique RMS, densité d’attaques, variation des intervalles de pulsation et répartition chromatique. Il expose aussi la moyenne des embeddings Discogs-EffNet, normalisée L2, en mode neuronal. Cette représentation peut servir de base à une similarité cosinus ; sa qualité de recherche n’a pas été évaluée et ses dimensions ne sont pas des étiquettes interprétables. Les vecteurs ne sont comparables qu’à modèle, empreinte, prétraitement et agrégation identiques.

## Vérifications réalisées

Environnement : macOS Apple Silicon, Python 3.12, Essentia TensorFlow `2.1b6.dev1389`, librosa `0.11.0`, NumPy `1.26.4`, SciPy `1.16.3`, Numba `0.61.2`. Les versions numériques sont fixées pour éviter les incompatibilités natives observées pendant les essais ; l’environnement complet est enregistré dans `uv.lock`.

La suite automatisée vérifie un signal synthétique à 120 BPM en do majeur, les intervalles temporels et dimensions, les entrées silencieuses/invalides/trop courtes/trop longues, les modèles absents/corrompus, la publication du JSON sans écrasement et sans valeurs non finies. Le test neuronal exécute les sept modèles réels sur une seconde, en interdisant les connexions réseau Python.

Les nouvelles statistiques sont vérifiées sur une sinusoïde de 440 Hz, un doublement de son amplitude, du bruit blanc déterministe et un changement d’amplitude d’un facteur dix. Ces tests contrôlent notamment la fréquence spectrale, le facteur de crête d’environ 3,01 dB, l’écart de niveau d’environ 6,02 dB et une plage RMS de 20 dB. Ils valident des propriétés mesurables, pas une précision de classification de genres. Le test neuronal vérifie également la dimension 1280 et la norme L2 du vecteur exporté.

Trois enregistrements réels ont également été analysés : une boucle de trompette, un extrait de livre parlé et un enregistrement de la Danse hongroise nº 5 de Brahms. Les JSON complets et les attributions sont dans [examples](../examples/). Ils vérifient le fonctionnement des chemins d’inférence et montrent leurs limites. Ils ne constituent **pas** un benchmark de précision musicale.

## Limites observées et non évaluées

- Le tracker de pulsation retourne environ 123 BPM sur la boucle de trompette de 5,33 secondes, dont la source annonce 90 BPM. La tonalité F est retrouvée, mais un extrait court ne valide pas la précision générale du tempo ou du mode.
- L’orchestre peut recevoir un style « bande originale » ou « baroque », ainsi qu’un score acoustique trop faible. Le vocabulaire Discogs couvre le classique, mais cela ne garantit pas la justesse de la classe choisie. Le classifieur « acoustique » n’est pas une mesure physique d’instrumentation.
- La parole seule peut recevoir une tonalité et un tempo artificiels de la part d’analyseurs conçus pour la musique. Un avertissement est émis si YAMNet donne un score de parole supérieur à 0,9 et un score de musique inférieur à 0,1 ; ce seuil est un diagnostic, pas une calibration validée.
- La base de timbre MFCC diffère de celle d’Echo Nest ; aucune distance entre ces deux espaces n’est définie. Les profils de hauteurs ne transcrivent pas les notes individuelles.
- La segmentation par changements statistiques ne reconnaît pas les couplets, refrains ou solos. Les onsets ne sont pas les frontières exactes des segments propriétaires.
- Une tonalité globale unique peut mal décrire une modulation, une musique modale ou atonale. Les pulsations peuvent être à moitié ou au double du tempo perçu.
- Le downmix mono peut réduire des composantes en opposition de phase. Le RMS dBFS n’est ni le loudness perceptif LUFS ni la fonction propriétaire d’Echo Nest.
- Pas d’évaluation quantitative sur un corpus annoté tenu à l’écart de l’entraînement, pas de calibration aux scores Echo Nest, pas de garantie par genre, langue ou époque.
- Pas de calcul validé de mètre, downbeats, tatums, énergie Echo Nest, speechiness Echo Nest ou liveness Echo Nest. Ces absences sont explicites, avec des valeurs nulles ou listes vides.

## Contraintes d’usage

Le traitement ne requiert aucun GPU ou compte externe. Il ne modifie pas le fichier source. Un fichier temporaire de décodage est supprimé à la sortie normale ou sur exception ; un arrêt brutal du processus peut laisser ce fichier dans le dossier temporaire du système.

Les poids MTG sont annoncés sous CC BY-NC-SA 4.0 pour un usage non commercial et Essentia sous AGPLv3. Voir [THIRD_PARTY.md](../THIRD_PARTY.md), notamment l’incohérence dans l’intitulé d’un fichier de licence amont. Ces contraintes doivent être clarifiées avant une exploitation commerciale.
