# JOURNAL — CODA

La session suivante lit ce fichier en premier. Entrées les plus récentes en haut.

---

## 2026-12-13 — Session 3 : phase B (dictionnaire de signes) — en cours

### Fait
- **Phase A validée** par Royston le 2026-12-13. Plan de la phase B validé, avec : fps d'origine gardé (pas de rééchantillonnage), signe raté retiré du dictionnaire (le mot sera épelé), MediaPipe dans le groupe uv `extract`, **chiffres 0 à 10 ajoutés** en plus de l'alphabet.
- Pipeline écrit en TDD (98 tests verts, ruff propre) : `models.py` (modèles MediaPipe vérifiés par empreinte SHA-256), `videos.py` (194 vidéos téléchargées, 0 échec), `extract.py`, `normalize.py`, `clean.py`, `quality.py`, `export.py`, `sign_page.py`, `alphabet.py`, `alphabet_page.py`.
- Constat : les vidéos jauvert sont stockées en 640×480 avec des pixels non carrés (affichées en 853×480), 14 images/s. Détails et mesures dans l'ADR 004.
- Royston a trouvé les squelettes « mauvais et incompréhensibles ». Diagnostic : corps et bras bons, **mains souvent perdues** (flou, 480p, mains qui se touchent). Deux corrections :
  - **seconde recherche de la main** sur un carré agrandi autour du poignet quand elle manque. Résultat sur les 194 signes (`reports/extraction.json`) : main trouvée sur **95 % des images en médiane** (76 % avant), minimum 35 % (31 % avant). Signes avec alerte (`reports/signes_qualite.json`) : **22 sur 194** (40 avant) ;
  - **nouvelle page de vérification** : à gauche la vidéo zoomée avec le squelette par-dessus, à droite le squelette seul.
- **Alphabet, option A choisie par Royston** : le découpage automatique exact en 26 lettres se trompait de place. La vidéo est donc découpée en 63 morceaux (45 lettres, 18 chiffres, au moins 0,4 s chacun), et Royston dit sur la page `alphabet.html` ce que montre chaque morceau, en comparant à un tableau de l'alphabet LSF.
- `make videos` télécharge aussi la vidéo de l'alphabet (yt-dlp) ; nouvelles cibles `make alphabet-candidates` et `make alphabet-segments`.

### En cours
- **Royston vérifie les signes demain, sur son portable, un par un.**

### Prochaine action — sur le portable
1. Installer les outils s'ils manquent : `winget install astral-sh.uv ezwinports.make OpenJS.NodeJS.24` (puis rouvrir le terminal).
2. `git pull` (ou `git clone https://github.com/GnanapragasamRoyston/CODA`), puis à la racine :
   - `make setup` (Python, modèles MediaPipe, site) ;
   - `make videos` (vidéos des signes et de l'alphabet) ;
   - `make extract` (environ 15 minutes) ;
   - `make clean-poses` puis `make verify`.
3. Ouvrir `pipeline/verify/out/signes.html` : pour chaque signe, **Bon** ou **À refaire** (+ commentaire). Les choix restent dans le navigateur ; à la fin, **Exporter** et mettre `verification.csv` dans `data/`.
4. Ensuite (Claude) : `make export`, traitement des signes « à refaire », puis l'alphabet : `make alphabet-candidates`, page `pipeline/verify/out/alphabet.html` à étiqueter par Royston.

### Problèmes / en attente
- Deux morceaux de l'alphabet durent plus de 2 s (n° 26 et 27, vers 31,5 à 37 s) : ils peuvent contenir deux lettres. À voir pendant l'étiquetage.
- Si les squelettes restent jugés mauvais après vérification : préparer une décision sur la source des données (corpus de recherche, licences NC).
- Reste à faire en fin de phase : `/code-review`, compléter l'ADR 004 (recherche autour du poignet, calibrage, alphabet), `data/SOURCES.md`, `docs/architecture.md`, `LEARNING.md`, récap B.
- **Ce commit est un point de sauvegarde demandé par Royston** pour continuer sur le portable : la revue de code de la phase B n'est pas encore faite.

---

## 2026-12-13 — Session 2 : installation de l'environnement

### Fait
- Outils installés avec winget sur la machine de Royston : **uv 0.13.15**, **GNU Make 4.4.1**, **ffmpeg 9.1** (pour la phase B).
- **Node 22 remplacé par Node 24.22.3** (même version que la CI). Attention : le paquet winget `OpenJS.NodeJS.LTS` installe maintenant **Node 26**, il faut prendre `OpenJS.NodeJS.24`.
- `make setup` équivalent fait (`uv sync`, `npm ci`, Chromium pour Playwright).
- Contrôles au vert en local : `make test` (37 tests Python + contrôle du vocabulaire + 3 tests Vitest), `make lint`, `make e2e` (2 tests Playwright).

### Prochaine action
- Inchangée : validation de la phase A par Royston, puis `/plan` de la phase B.

### Problèmes / en attente
- Avertissement sans gravité dans Vitest : le plugin `vite-tsconfig-paths` peut être remplacé par l'option native `resolve.tsconfigPaths`. À nettoyer plus tard.
- `make` et ffmpeg sont maintenant installés : le point correspondant de la session 1 est réglé.

---

## 2026-12-08 — Session 1 : phase A (Démarrage) — terminée, en attente de validation

### Fait
- **Décisions de Royston :**
  - Thème : **A — Rencontre et vie quotidienne** (ADR 002).
  - Alphabet : vidéo « Alphabet et Chiffres en LSF » de **Laura Jauvert** (licence CC BY), **sans demander son accord pour l'instant** ; on la cite et on la remercie partout (ADR 003). Le message `docs/messages/01-laura-jauvert.md` n'est pas envoyé.
  - Associations : Val-de-Marne (94). Royston ne signe pas et ne connaît pas encore de personnes sourdes ou signeuses.
  - Vocabulaire : **194 mots, tous gardés** (`data/validation_vocabulaire.csv`, export de la page de validation, 2026-12-08 00:25).
- **Dépôt** : https://github.com/GnanapragasamRoyston/CODA (public), branche `main`, premier commit `6fee7ff`.
- **CI verte** sur ce commit : [pipeline](https://github.com/GnanapragasamRoyston/CODA/actions/runs/47945456155) et [web](https://github.com/GnanapragasamRoyston/CODA/actions/runs/47945455900).
- **Pipeline** (Python 3.12 via uv) : `download.py` (index des 1 141 vidéos → `data/lsf_data_index.csv`), `vocabulary.py` (contrôle du vocabulaire), `vocab_page.py` (page de validation). 37 tests, couverture 96 %.
- **Site** : Next.js 16, accueil provisoire avec crédit à Laura Jauvert ; Vitest (3 tests) et Playwright (ordinateur + téléphone).
- **Docs** : SPEC déplacée dans `docs/`, architecture, ADR 001-003, `data/SOURCES.md`, `LEARNING.md` (phase A), messages aux associations.
- **Revue de code** : 3 bugs corrigés avec tests (ligatures œ/æ effacées dans les gloses, catégories en double dans la page, gloses en double non bloquées) + 6 détails corrigés.
- **Récap A** déposé dans Drive : `CODA / 1. Récaps et diapos / Récap A – Démarrage` (Google Slides, 6 diapos) : https://docs.google.com/presentation/d/1bGjWv8YzsRnXQQ-01B7OB3WE0Z51rIKcbsksKT5hARo/edit

### Constats utiles pour la suite
- Les vidéos jauvert font **853×480** (et non 640×480 comme dans la SPEC). Images par seconde : à mesurer en phase B.
- Les vidéos jauvert viennent de **plusieurs tournages** (ex. `bonjour`, `fille` : plan large, autre décor ; `famille`, `maman` : plan serré). La normalisation (repère épaules, échelle) de la phase B est donc indispensable.
- jsDelivr refuse les noms de fichiers accentués : on passe par `raw.githubusercontent.com`.

### En cours
- Rien. La phase A attend la validation de Royston.

### Prochaine action
1. **Royston** : valider la phase A ; confirmer que c'est bien lui qui a exporté `validation_vocabulaire.csv` ; vérifier et envoyer les messages aux associations du 94 (`docs/messages/02-associations-94.md`).
2. **Claude** (après validation) : `/plan` de la phase B — téléchargement des 194 vidéos + alphabet, extraction MediaPipe, nettoyage, score qualité, page de vérification des signes.

### Problèmes / en attente
- `make` et ffmpeg ne sont pas installés sur la machine de Royston (seul Python a été autorisé). Les commandes du Makefile marchent à la main (`cd pipeline && uv run …`). ffmpeg sera peut-être nécessaire en phase B : à demander.
- Les coordonnées des associations du 94 sont à vérifier avant envoi.
