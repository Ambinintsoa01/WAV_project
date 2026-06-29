Je vais créer une application Python interactive qui vous guide à travers toutes les étapes du TP. Laissez-moi d'abord lire le skill frontend si nécessaire, puis construire l'outil.Testons que le script fonctionne correctement en générant un fichier WAV de test et en le parsant :Tout fonctionne. Copions le fichier en sortie :Voici ce que le script couvre, étape par étape du TP :

**Utilisation :** `python3 wav_manipulator.py` puis suivez le menu interactif. Fournissez un fichier `.wav` à l'option 1 pour commencer.

**Étape 1 – Parsing (options 2 & 3)**
Parse manuellement les chunks RIFF, fmt, data en Little-Endian avec `int.from_bytes()`. Affiche l'en-tête complet et un dump hexadécimal des 44 premiers octets.

**Étape 2 – Réduction qualité (options 4 & 5)**
- Sous-échantillonnage ÷2 par moyenne ou maximum de paires consécutives, avec mise à jour du `SampleRate` dans l'en-tête.
- Réduction de quantification (ex : 16→8 bits) via décalage à droite (`>> shift`), qui divise les amplitudes sans déformer la forme d'onde.

**Étape 3 – Traitement signal (options 6 & 7)**
- Dé-saturation par **soft-clipping tanh** : les échantillons saturés sont adoucis plutôt que coupés brutalement.
- Normalisation : détecte l'amplitude max, calcule le gain optimal, applique sur tout le tableau.

**Étape 4 – Spatialisation (options 8, 9, 10)**
- Extraction canal gauche (dé-entrelacement `[0::2]`).
- 2.0 → 2.1 : canal LFE = moyenne L+R, entrelacé `[L, R, Sub]`.
- 2.0 → 5.1 : 6 canaux `[L, R, C, LFE, Ls, Rs]`, `ByteRate` recalculé.

**Étape 6 – Synthèse (options 11 & 12)**
- Génère mathématiquement un sinus pur à 440 Hz.
- Version 5.1 avec son "tournant" : l'amplitude de chaque canal varie en cosinus pour simuler un déplacement spatial.