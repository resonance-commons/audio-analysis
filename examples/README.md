# Exemples réels

Ces fichiers JSON ont été produits par l’analyseur local, sans appeler de service d’analyse. Les enregistrements ne sont pas redistribués ici. Les noms de fichiers et empreintes de source figurent dans chaque résultat. Les tags de conteneur restent non vérifiés.

| JSON | Source audio | Attribution et licence annoncées par librosa |
| --- | --- | --- |
| [trumpet.json](trumpet.json) | [Boucle de trompette](https://librosa.org/data/audio/sorohanro_-_solo-trumpet-06.ogg) | Mihai Sorohan, « Jazz Trumpet Loops Pack in F 90 bpm », [Freesound](https://freesound.org/s/77711/), CC BY 3.0 |
| [libri1.json](libri1.json) | [Extrait de livre parlé](https://librosa.org/data/audio/5703-47212-0000.ogg) | « Ashiel Mystery — A Detective Story », chapitre 2, lu par Garth Comira ; [LibriSpeech SLR12](https://www.openslr.org/12/), CC BY 4.0 |
| [brahms.json](brahms.json) | [Danse hongroise nº 5](https://librosa.org/data/audio/Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_(string_orchestra).ogg) | Johannes Brahms / US Army Strings, [Musopen](https://musopen.org/music/43805-hungarian-dance-no-5-in-f-sharp-minor-woo-1-string-orchestra-arr/), domaine public |

Les notices d’origine sont disponibles à la même URL audio en remplaçant `.ogg` par `.txt`. Ces essais démontrent le fonctionnement des réseaux et permettent d’inspecter leurs erreurs ; ils ne valident pas statistiquement leur précision. En particulier, le tempo de la courte boucle de trompette est mal estimé. Voir [la fiche du système](../docs/model-card.md).

Pour reproduire un exemple, télécharger explicitement l’audio choisi, puis lancer :

```sh
uv run --locked audio-analysis analyze fichier.ogg -o nouvel-exemple.json
```
