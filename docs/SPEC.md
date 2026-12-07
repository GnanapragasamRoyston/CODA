# SPEC — CODA

## 1. Vision

**CODA** traduit une phrase écrite en **français** en **langue des signes française (LSF)**, signée par un squelette animé dans le navigateur. Trois versions se suivent :

1. **V1 — Assemblage** : la phrase devient une suite de gloses LSF (une étiquette par signe), chaque glose est cherchée dans un dictionnaire de signes extraits de vidéos de vrais signeurs, et les signes sont enchaînés avec des transitions.
2. **V1.5 — Correction d'apprentissage** : l'utilisateur choisit un mot, regarde le signe, le refait devant sa webcam, et CODA compare son geste au modèle (note + conseils).
3. **V2 — Modèle génératif** : un modèle entraîné sur des corpus LSF produit directement les mouvements à partir du texte ou des gloses, plus fluide que l'assemblage. La V1 reste en ligne à côté.

Argument recruteur : le projet enchaîne du **NLP** (français → gloses avec un LLM contraint), de la **vision par ordinateur** (extraction et nettoyage de poses), du **traitement de séries temporelles** (alignement, comparaison de gestes) et, en V2, de la **génération de mouvement** sur des données rares. La génération texte → signes reste peu explorée par rapport au sens signes → texte.

**Ce que CODA n'est pas** : un traducteur universel. C'est un **prototype sur un domaine précis**, avec un vocabulaire de 150 à 200 signes. L'usage complet de l'espace, du regard et des expressions du visage relève de la recherche. La LSF a sa propre grammaire : ce n'est pas du « français signé ».

**Hors périmètre pour l'instant** : la lecture signes → parole (mise de côté), l'avatar 3D réaliste.

## 2. Sources de données

### 2.1 Dictionnaire V1 — LSF_data (parlr/lsf-data, licence MIT)
- 1 140 vidéos `.webm`, nom de fichier = mot français : `videos/{jauvert,elix,education-nationale}/<mot>.webm`.
- Signeuse `jauvert` : 640×480, 14 images/s. **Préférer un seul signeur** pour la cohérence visuelle ; mélanger seulement si un mot manque, en le notant.
- Hugging Face (`Langue-des-signes-francaise/LSF_data`) peut être bloqué : passer par GitHub avec `git clone --filter=blob:none --no-checkout`, puis récupérer les fichiers un par un.
- **Pas d'alphabet signé (A–Z)** dans cette base, ni « je », ni « nom ». Le README de lsf-data cite la chaîne YouTube de Laura Jauvert « Alphabet et Chiffres en LSF » : vérifier les droits, demander l'autorisation, ou faire filmer Royston. Décision de Royston, ADR obligatoire.
- Toutes les sources et licences dans `data/SOURCES.md`.

### 2.2 Corpus de recherche (V2)
| Corpus | Contenu | Licence / accès |
|---|---|---|
| Dicta-Sign-LSF-v2 (LISN) | 11 h de dialogues, 35 000 unités annotées, poses OpenPose | CC BY-NC-SA 4.0 |
| MEDIAPI-SKEL | squelettes OpenPose de plus de 100 signeurs, sous-titrés | Ortolang |
| Mediapi-RGB | gros corpus vidéo ↔ texte | CC BY-NC-SA 4.0 |
| Rosetta-LSF | corpus aligné français ↔ LSF pour la traduction texte → signes | recherche publique |
| Matignon-LSF | comptes rendus du Conseil des ministres interprétés | à vérifier (non publié en mars 2025) |

**Licences NC** : pas de problème pour un portfolio, mais CODA ne pourra pas être vendu s'il les utilise. À écrire dans le README.

### 2.3 Données de l'appli
- Signalements « signe faux » envoyés depuis le site (phrase, glose, commentaire), sans donnée personnelle.
- V1.5 : la webcam est traitée **uniquement dans le navigateur**, aucune image n'est envoyée ni stockée.

## 3. Architecture

```
            ┌──────────────────── pipeline/ (hors ligne, une fois) ────────────────────┐
LSF_data ──► téléchargement ──► MediaPipe (pose, mains, visage) ──► nettoyage
  .webm                          détection visage sur tête agrandie   découpe début/fin
                                 filtre fausses mains                 lissage, trous comblés
                                                                      normalisation taille/position
                                                     ▼
                                   score qualité ──► page de vérification (Royston : bon / à refaire)
                                                     ▼
                                   web/public/signes/<GLOSE>.json (compressé) + index.json
            └───────────────────────────────────────────────────────────────────────────┘

            ┌──────────────────────────── web/ (Next.js, Vercel) ─────────────────────────┐
phrase ──► route serveur /api/gloses ──► Gemini Flash (vocabulaire imposé, sortie JSON validée)
                                                     ▼
              gloses ──► recherche dans le dictionnaire / épellation ──► suite de poses
                                                     ▼
              lecteur Canvas 2D : transitions interpolées, vitesse, glose surlignée
   (V1.5) webcam ──► MediaPipe navigateur ──► comparaison au signe de référence ──► note + conseils
   (V2)   gloses ──► modèle ONNX (onnxruntime-web) ──► poses générées
            └───────────────────────────────────────────────────────────────────────────┘
```

Schéma Mermaid à produire dans `docs/architecture.md` et dans le README.

## 4. Arborescence cible

```
coda/
├── CLAUDE.md
├── README.md
├── Makefile
├── .env.example                  # GEMINI_API_KEY
├── .gitignore                    # data/raw/, data/poses_raw/, .env, node_modules/, *.task
├── .github/workflows/
│   ├── ci-pipeline.yml           # ruff, pytest
│   └── ci-web.yml                # lint, typecheck, vitest, playwright
├── config/
│   └── settings.yaml             # signeur préféré, seuils qualité, lissage, fps cible
├── data/
│   ├── raw/                      # gitignoré : vidéos téléchargées
│   ├── poses_raw/                # gitignoré : sorties MediaPipe brutes
│   ├── vocabulaire.csv           # mot, glose, fichier vidéo, signeur (validé par Royston)
│   ├── verification.csv          # glose, statut (bon / à refaire), commentaire
│   └── SOURCES.md                # sources et licences
├── reports/                      # métriques générées (qualité des signes, éval gloses, V1.5, V2)
├── pipeline/
│   ├── pyproject.toml
│   ├── src/coda_pipeline/
│   │   ├── download.py           # clone partiel lsf-data, fichiers un par un
│   │   ├── extract.py            # MediaPipe Tasks, reprise possible
│   │   ├── clean.py              # découpe, lissage, trous, fausses mains
│   │   ├── normalize.py          # repère épaules, échelle
│   │   ├── quality.py            # score automatique
│   │   ├── alphabet.py           # traitement des lettres
│   │   └── export.py             # JSON compressés pour le web
│   ├── verify/                   # page de vérification locale
│   └── tests/
├── eval/
│   ├── phrases_test.json         # phrases du thème + gloses attendues
│   └── eval_gloses.py
├── web/
│   ├── package.json
│   ├── app/                      # pages + app/api/gloses/route.ts
│   ├── components/               # Player, SkeletonCanvas, GlossBar, (V1.5) WebcamCoach
│   ├── lib/                      # interpolation, dictionnaire, épellation, comparaison
│   ├── public/signes/            # signes exportés + index.json
│   └── tests/                    # vitest + playwright
├── training/                     # V2 : notebooks, entraînement, export ONNX
└── docs/
    ├── SPEC.md
    ├── architecture.md
    ├── LEARNING.md
    ├── JOURNAL.md
    ├── recaps/                   # copie locale si Drive inaccessible
    └── decisions/
```

## 5. Formats de données

### Signe (`web/public/signes/<GLOSE>.json`)
| Champ | Contenu |
|---|---|
| `glose` | étiquette en majuscules (`BONJOUR`) |
| `mot` | mot français d'origine |
| `signeur`, `source`, `licence` | traçabilité |
| `fps` | images par seconde après rééchantillonnage |
| `frames` | liste d'images : `pose` (haut du corps), `left`, `right` (21 points chacune), `face` (sous-ensemble : sourcils, yeux, bouche) |

Coordonnées **normalisées** : origine au milieu des épaules, unité = largeur d'épaules. Valeurs arrondies pour alléger les fichiers. Une main absente = `null`, jamais des zéros.

### Sortie du LLM (`/api/gloses`)
```json
{ "gloses": [
  { "type": "signe", "glose": "BONJOUR" },
  { "type": "epellation", "lettres": "ROYSTON" }
] }
```
Validée par schéma côté serveur. Une glose absente du dictionnaire est rejetée et remplacée par l'épellation du mot.

## 6. Traitement et machine learning

### 6.1 Extraction et nettoyage des poses (V1)
- MediaPipe Tasks (modèles `.task` pose, mains, visage), traitement hors ligne, résultat stocké une fois.
- Nettoyage : découpe des moments au repos en début et fin, lissage des tremblements, comblement des courtes disparitions d'une main, rejet des fausses mains (poignet loin du poignet du squelette), normalisation.
- **Score qualité** par signe : part d'images sans main, sauts brusques, durée anormale → `reports/signes_qualite.json`. Les signes douteux passent en premier dans la page de vérification.
- Seuls les signes marqués « bon » par Royston sont exportés.

### 6.2 Français → gloses (V1)
- API Gemini, modèle Flash, offre gratuite, appel depuis une route serveur uniquement.
- Prompt contraint : ordre de la LSF (repères de temps et de lieu d'abord), vocabulaire limité au dictionnaire fourni, synonyme du dictionnaire sinon épellation, sortie JSON stricte.
- **Évaluation** : `eval/phrases_test.json` (au moins 30 phrases du thème, gloses attendues validées par Royston). Métrique : part de phrases exactes et distance d'édition moyenne entre gloses → `reports/eval_gloses.json`. Seuil V1 : au moins 80 % de phrases correctes.
- Limite d'usage côté serveur pour rester dans le quota gratuit, message clair si on l'atteint.

### 6.3 Animation (V1)
- Transitions : interpolation entre la dernière image d'un signe et la première du suivant, avec accélération et ralentissement, durée proportionnelle à la distance parcourue par les mains.
- 2 ou 3 styles d'affichage comparés (squelette, mains dessinées, silhouette) ; **choix de Royston**, ADR.
- Cible : 60 images/s sur un portable ordinaire et sur téléphone.

### 6.4 Correction d'apprentissage (V1.5)
- MediaPipe dans le navigateur, mêmes normalisations que le dictionnaire.
- Comparaison au signe de référence en tolérant une vitesse différente (alignement temporel, par exemple DTW) sur les mains et les poignets.
- Note sur 100 et 1 ou 2 conseils lisibles (« main trop basse », « mouvement trop court », « forme de main différente »).
- Calibrage avec Royston (gestes bien faits / mal faits exprès) → `reports/coach_calibrage.json`.

### 6.5 Modèle génératif (V2)
- Phase de **cadrage** d'abord : corpus retenu (accès, licence), approche, coût.
- Approches à comparer : signes découpés en jetons + modèle de langage (façon SOKE, *Signs as Tokens*), images-clés (façon SignSparK), diffusion de mouvement.
- Entraînement sur Colab / Kaggle (GPU gratuits avec quotas). Budget GPU éventuel : **décision de Royston** au cadrage.
- Commencer petit : un modèle minuscule sur le vocabulaire de la V1, comparé à l'assemblage.
- Export ONNX + `onnxruntime-web` pour rester sans serveur GPU.
- Métriques : erreur de position des points clés, reconnaissance par un classifieur de signes, avis de signeurs.

## 7. Site web (Next.js)

Pages :
1. **Accueil** : CODA en deux phrases, zone de texte, exemples cliquables du thème, lecteur avec gloses affichées
2. **Vocabulaire** : liste des mots connus, chaque signe consultable seul
3. **À propos** : prototype sur un thème précis, sources et licences, place de la communauté sourde, remerciements aux testeurs
4. **Comment ça marche** : le schéma phrase → gloses → squelettes → animation, pour les recruteurs
5. **(V1.5) S'entraîner** : choix d'un mot, démonstration, webcam, note, historique local

Lecteur : lecture, pause, rejouer, vitesse 0,5× / 1×, glose en cours surlignée, export GIF ou vidéo. Bouton « signaler un signe faux ».
Exigences : responsive, mode sombre, accessibilité de base (contrastes, labels, navigation clavier). Tests : Vitest (interpolation, épellation, recherche dans le dictionnaire), Playwright (phrase → animation).

## 8. Déploiement

- Site et route `/api/gloses` sur **Vercel** (gratuit). `GEMINI_API_KEY` en variable d'environnement côté serveur.
- Signes servis en fichiers statiques.
- Pas de Hugging Face Spaces (le calcul n'y est plus gratuit), pas de GPU permanent.
- Plus tard, en option : un VPS (OVH / Hetzner) + Coolify pour regrouper les projets. Décision de Royston.

## 9. Ce que seul Royston fait
- Créer ses comptes : dépôt GitHub `coda`, clé Google AI Studio, Vercel, Colab / Kaggle.
- Décider : thème et vocabulaire, source de l'alphabet, style d'affichage, budget V2, corpus et approche V2.
- Valider : chaque signe (page de vérification), les phrases de test, la lisibilité de l'animation, les textes du site, la justesse des conseils V1.5.
- Envoyer en son nom les messages aux associations de personnes sourdes et les demandes d'accès aux corpus (rédigés par Claude), et faire passer les tests.

## 10. Phases

Chaque phase : `/plan` → validation de Royston → `/tdd` → `/code-review` → commit → entrée `LEARNING.md` → récap vulgarisé dans Drive. La phase suivante démarre dès la validation.

| # | Phase | Critère de fin |
|---|---|---|
| A | Démarrage | dépôt, Makefile, CI verte, `CLAUDE.md`, `JOURNAL.md` ; thème choisi ; `vocabulaire.csv` (150 à 200 mots) validé ; solution pour l'alphabet décidée (ADR) ; messages aux associations rédigés |
| B | Dictionnaire de signes | `make extract` + `make clean-poses` sur tout le vocabulaire ; score qualité ; chaque signe marqué « bon » ou retiré ; lettres traitées si la source est prête |
| C | Français → signes | `/api/gloses` avec Gemini, `eval_gloses.json` ≥ 80 % sur au moins 30 phrases ; prototype phrase → signes enchaînés dans le navigateur |
| D | Animation fluide | transitions, style choisi par Royston, commandes du lecteur, 10 phrases sans saut visible, export GIF |
| E | Mise en ligne | site public sur Vercel, pages Accueil / Vocabulaire / À propos / Comment ça marche, limite d'usage, README soigné |
| **—** | **V1 montrable** | URL publique ; Royston peut l'ajouter au CV et la montrer en entretien |
| F | Tests et corrections | au moins 3 personnes sourdes ou signeuses ont testé ; retours classés ; problèmes graves corrigés ; synthèse dans le récap |
| G | V1.5 webcam | sur 20 mots, la note sépare nettement bon et mauvais geste ; conseils jugés justes par Royston ; `coach_calibrage.json` |
| H | V2 modèle génératif | cadrage validé (corpus, approche, budget) puis premier modèle entraîné, comparé à l'assemblage, exporté en ONNX et jouable dans le site |
| I | README final | pitch, GIF, schéma, résultats réels, choix techniques, limites, relance |

## 11. Contraintes et pièges connus
- **MediaPipe 1.3** (pip, Python 3.13) : `mp.solutions` n'existe plus → API Tasks avec les modèles `.task` téléchargés depuis `storage.googleapis.com` ; paquets système `libegl1` et `libgles2` nécessaires.
- Visage trop petit sur les plans larges → détection sur un recadrage agrandi de la tête.
- Fausses mains détectées → rejeter une main dont le poignet est loin du poignet du squelette.
- Vidéos à 14 images/s → rééchantillonner proprement, ne pas inventer de mouvement.
- Hugging Face parfois bloqué → GitHub `parlr/lsf-data`.
- Pas d'alphabet dans LSF_data → source externe à décider (§ 2.1).
- Signeurs différents dans LSF_data → tailles et styles différents : normaliser, et préférer un seul signeur.
- Le nettoyage des données prend toujours plus de temps que prévu.
- Clé Gemini : jamais côté navigateur ; quota gratuit limité. L'abonnement Gemini Pro ne donne pas accès à l'API.
- Avatar 3D : gros risque de dérapage → 2D d'abord.
- Sans avis de personnes sourdes, on produit vite des animations jugées peu naturelles, voire fausses : les contacter dès la phase A.
- Ne jamais commiter `data/raw/`, `data/poses_raw/`, `.env`, `node_modules/`, les modèles `.task`.

## 12. Définition de « terminé » pour le CV
- Dépôt public, README complet, CI verte, relance documentée (`make setup` + `make web`).
- URL publique qui répond, sur ordinateur et sur téléphone.
- Tous les chiffres du README proviennent de `reports/`.
- Sources et licences citées, limites écrites honnêtement (prototype sur un thème, licences NC).
- Au moins 3 testeurs sourds ou signeurs ont donné leur avis.
- Royston sait expliquer chaque phase (`docs/LEARNING.md`) et a reçu un récap vulgarisé par phase dans Drive.
