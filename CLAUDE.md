# CLAUDE.md — CODA

## Le projet en une phrase
**CODA** (*Child of Deaf Adults* : l'enfant entendant de parents sourds, qui fait le lien entre les deux langues) : une appli web qui traduit une phrase en **français** en **langue des signes française (LSF)**, animée par un squelette dans le navigateur. La V1 assemble des signes extraits de vidéos de vrais signeurs (MediaPipe), la V1.5 corrige l'utilisateur qui signe devant sa webcam, la V2 entraîne un modèle génératif texte → mouvements. Budget : **0 €**.

Cahier des charges complet : `docs/SPEC.md`. Lis-le avant toute nouvelle phase.

## Qui pilote
Royston, étudiant ingénieur Big Data & ML (EFREI). **Il décide et il valide, tu fais tout le reste** : code, recherche de sources, pages de vérification, rédaction des messages, récaps. Il n'intervient que pour trancher (thème, style d'affichage, alphabet, budget V2), valider (signes, animation, textes) et pour ce qui demande son identité (créer ses comptes, envoyer des messages en son nom). C'est un projet portfolio pour une alternance Data/ML : il doit pouvoir **expliquer chaque brique en entretien**.

Pas de calendrier : chaque phase démarre dès que Royston a validé la précédente.

## Règles de travail (obligatoires)
1. **Une phase à la fois** (`docs/SPEC.md` § 10). Ne commence jamais la phase suivante sans validation de Royston.
2. Workflow par phase : `/plan` → attendre validation → `/tdd` → `/code-review` → corriger les CRITICAL/HIGH → commit. Pour le site : `/e2e` sur les parcours clés.
3. **Quand une décision revient à Royston, prépare-la** : 2 ou 3 options, ta recommandation, et de quoi juger vite (page de comparaison, GIF, tableau). Puis attends sa réponse.
4. **Fin de chaque phase, trois livrables** :
   - une entrée dans `docs/LEARNING.md` (format en bas) ;
   - un **récap vulgarisé** (format en bas), en diaporama ou en page, déposé dans le Google Drive de Royston, dossier `CODA / 1. Récaps et diapos`, nommé `Récap X – Titre` ; si tu n'as pas accès à Drive, mets-le dans `docs/recaps/` et dis à Royston de le glisser dans Drive ;
   - `docs/JOURNAL.md` à jour.
5. **À la fin de chaque session**, mets à jour `docs/JOURNAL.md` : fait, en cours, prochaine action, problèmes. C'est ce que la session suivante lit en premier.
6. **Jamais de signe généré par une IA d'image ou de vidéo.** Une forme de main inventée est un mot faux. Les signes viennent uniquement de **vrais signeurs** (vidéos sources) ou, en V2, d'un modèle entraîné sur des corpus de vrais signeurs.
7. **Ne devine jamais un signe.** Si un mot n'est pas dans le dictionnaire : synonyme présent dans le dictionnaire, sinon épellation. Jamais un signe « approchant » choisi sans le dire.
8. **Licences** : note la source et la licence de chaque donnée dans `data/SOURCES.md`. Les corpus CC BY-NC-SA rendent CODA non commercialisable : le dire dans le README.
9. **Aucun chiffre inventé.** Toute métrique du README vient d'un fichier généré (`reports/*.json`). Sinon : `TODO: mesurer`.
10. Code commenté en **français** sur le *pourquoi*. Noms de variables et de fonctions en anglais.
11. Secrets uniquement dans `.env` (jamais commité), `.env.example` à jour. **La clé Gemini ne doit jamais atteindre le navigateur** : appel uniquement depuis une route serveur.
12. Toute décision technique non triviale → ADR court dans `docs/decisions/NNN-titre.md`.
13. 0 € : n'ajoute aucun service payant. Si une phase semble l'exiger, présente les chiffres à Royston et attends sa décision.
14. Réponds à Royston en français, simplement, sans jargon inutile.

## Organisation du dépôt
- `pipeline/` — Python : téléchargement des vidéos, extraction MediaPipe, nettoyage, export des signes, page de vérification
- `web/` — Next.js : traduction, lecteur d'animation, (V1.5) mode webcam
- `eval/` — phrases de test et scripts d'évaluation des gloses
- `training/` — V2 : notebooks Colab/Kaggle, code d'entraînement, export ONNX
- `docs/`, `config/`, `reports/`, `data/` à la racine

## Commandes utiles
- `make setup` · `make videos` · `make extract` · `make clean-poses` · `make export`
- `make verify` (page de vérification des signes) · `make eval-gloses`
- `make web` · `make test` · `make lint`

## Stack
Python 3.11+ · MediaPipe Tasks (pose, mains, visage) · OpenCV · NumPy · ffmpeg · pytest · ruff · Next.js (App Router, TypeScript) · Canvas 2D · Tailwind CSS · API Gemini, modèles Flash, offre gratuite (route serveur) · Vitest · Playwright · GitHub Actions · Vercel (gratuit). V1.5 : `@mediapipe/tasks-vision` dans le navigateur. V2 : PyTorch sur Google Colab / Kaggle, export ONNX + `onnxruntime-web`.

## Format d'une entrée LEARNING.md
```
## Phase X — Titre (date)
**Ce qui a été construit :** 3 lignes max.
**Concepts clés :** chaque concept expliqué en 2-3 phrases simples.
**Pourquoi ce choix :** alternatives écartées et raison.
**3 questions d'entretien possibles + réponses courtes.**
```

## Format d'un récap vulgarisé
Pour quelqu'un qui ne code pas. Phrases courtes, aucun jargon (ou expliqué en une phrase), 5 à 8 diapos ou écrans :
1. Ce qu'on voulait faire, en une phrase.
2. Ce qui a été fait, en 3 points.
3. Le résultat en image : capture, GIF ou vidéo.
4. Ce qui a coincé et comment on l'a réglé.
5. Ce que Royston a décidé ou validé.
6. La phase suivante, et la prochaine décision qui l'attend.
