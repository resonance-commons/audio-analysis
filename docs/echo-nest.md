# Ce que fournissait The Echo Nest

Recherche effectuée le 17 décembre 2026 dans la documentation archivée du client officiel **pyechonest 7.2.1**, dans son code source et dans la documentation des modèles Essentia. Les versions de l’API ont évolué : il ne faut pas assimiler chaque champ ultérieur de Spotify à un champ présent dans toutes les versions d’Echo Nest.

## Analyse d’un enregistrement

Le service acceptait un fichier ou une URL, ou retrouvait une analyse par identifiant ou MD5. Le client distinguait une **Track**, c’est-à-dire un enregistrement, d’une **Song**, reliée au catalogue musical. L’analyse comprenait :

| Famille | Informations accessibles |
| --- | --- |
| Résumé audio | `duration`, `tempo`, `key`, `mode`, `time_signature`, `loudness`, `danceability`, `energy`, `acousticness`, `liveness`, `speechiness`, `valence` ; disponibilité selon version |
| Pulsation et mètre | `beats`, `bars`, `tatums` : positions, durées et indices de confiance |
| Structure | `sections` : grandes sections et descripteurs locaux ; `end_of_fade_in`, `start_of_fade_out` |
| Segmentation fine | `segments` : positions, durées, confiance, profils de hauteurs et de timbre, niveaux sonores de début et de maximum, instant du maximum |
| Fiabilité | `tempo_confidence`, `key_confidence`, `mode_confidence`, `time_signature_confidence` |
| Technique | Canaux, fréquence d’échantillonnage, nombre d’échantillons, codec/décodeur, version de l’analyseur, métadonnées, MD5 du fichier et de l’audio décodé |
| Empreintes et synchronisation | ENMFP (`codestring`), Echoprint (`echoprintstring`), `synchstring` et versions associées |
| Liens au catalogue | Titre, artiste, identifiants de piste/chanson/artiste, quand reconnus ; URL temporaire de l’analyse complète |

Les hauteurs étaient représentées par douze classes de notes ; le timbre par un vecteur de douze dimensions dans une base propre à l’analyseur. Une sortie locale de douze MFCC n’est donc pas interchangeable avec le timbre d’Echo Nest.

`instrumentalness` est également fourni par cet outil local, grâce à un classifieur voix/instrumental. Il ne figure pas dans la liste d’attributs de `Track` du client officiel consulté : on ne le présente pas comme une preuve de disponibilité dans cette ancienne version de l’API.

Les commentaires anciens de `track.py` contiennent des incohérences de libellé concernant `key` et `mode`. Le contrat local est explicite : **C=0, C♯=1, …, B=11 ; mineur=0, majeur=1**. Il ne s’agit pas d’une garantie de compatibilité avec un ancien consommateur de cette API.

## Connaissance des artistes et chansons

L’autre partie du service provenait de l’indexation de documents et de catalogues, pas seulement de l’audio :

- Identités et correspondances avec d’autres catalogues (`foreign_id`), titres, artistes, enregistrements, liens et extraits commerciaux.
- Popularité instantanée (`hotttnesss`) d’une chanson ou d’un artiste ; familiarité de l’artiste.
- Genres et termes descriptifs associés aux artistes, avec poids/fréquences ; types de chansons.
- Artistes similaires, recherches et génération de playlists selon contraintes.
- Localisation, années d’activité, biographies, images, vidéos, URLs et comptes sociaux.
- Actualités, blogs, critiques et nombres de documents associés.

On peut estimer des genres ou comparer des représentations audio ; on ne peut pas apprendre le succès actuel, la biographie ou la ville d’un artiste en écoutant une piste inconnue. Une réplique de cette partie exige un catalogue externe et un mécanisme d’identification. Ce projet reste un analyseur local et ne connecte aucun compte.

## Choix de réalisation

Les invariants retenus avant l’implémentation sont les suivants :

1. Les secondes désignent la piste décodée complète ; lorsqu’ils sont estimés, les segments et sections partitionnent sa durée sans débordement. Le fichier n’est pas normalisé ni tronqué pour obtenir un résultat.
2. Chaque valeur a une méthode et une unité identifiables. Une mesure, une sortie de classifieur, une annotation intégrée et une information indisponible restent distinguables.
3. Pas de valeur artificielle par défaut : ni 4/4 systématique, ni applaudissements assimilés à du live, ni activation émotionnelle assimilée à l’énergie propriétaire.
4. L’inférence n’accède pas au réseau. Le téléchargement des seuls poids est une commande explicite, avec validation de taille et SHA-256.
5. Les entrées invalides échouent clairement. La publication du JSON est atomique et ne remplace jamais un fichier existant.

Essentia possède déjà les analyseurs de rythme, tonalité, fondus et segmentation statistique, ainsi que les prétraitements exacts des modèles. Ils sont réutilisés. Librosa possède l’analyse spectrale, les onsets, le chroma et les MFCC. Le code ajouté possède le décodage borné, l’assemblage des sorties et leur provenance. Aucun nouveau réseau n’est entraîné sans données annotées.

Les champs sans modèle suffisamment adapté sont exposés comme indisponibles. Pour reproduire les **échelles** d’Echo Nest, il faudrait un corpus audio légalement accessible avec les cibles correspondantes, une séparation des artistes entre entraînement et test, des têtes de régression adaptées, puis une évaluation et une calibration par descripteur. Les seules archives textuelles de l’API ne permettent pas cet entraînement.

## Sources consultées

- [Track — documentation officielle pyechonest archivée](https://echonest.github.io/pyechonest/track.html).
- [Track — source du client officiel](https://github.com/echonest/pyechonest/blob/master/pyechonest/track.py), contenu récupéré via l’[API GitHub](https://api.github.com/repos/echonest/pyechonest/contents/pyechonest/track.py), SHA de fichier `6483a1769aa0090a8e4a7861ac551fd066f4c06e`.
- [Song — documentation officielle archivée](https://echonest.github.io/pyechonest/song.html).
- [Artist — documentation officielle archivée](https://echonest.github.io/pyechonest/artist.html).
- [Modèles Essentia, exemples de prétraitement et d’inférence](https://essentia.upf.edu/models.html).
- [Meter d’Essentia](https://essentia.upf.edu/reference/std_Meter.html) : indiqué expérimental, non évalué, déconseillé. Il n’est pas utilisé pour remplir artificiellement `time_signature`.
- [Licences d’Essentia et de ses modèles](https://essentia.upf.edu/licensing_information.html).

Les URL, classes, métadonnées des sept modèles et empreintes de leurs poids sont conservées dans [models.lock.json](../src/audio_analysis/models.lock.json).
