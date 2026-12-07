# JOURNAL — CODA

La session suivante lit ce fichier en premier. Entrées les plus récentes en haut.

---

## 2026-12-08 — Session 1 : lancement de la phase A (Démarrage)

### Fait
- Lecture de `CLAUDE.md` et `SPEC.md`. Plan de la phase A présenté à Royston.
- **Décisions de Royston :**
  - Thème : **A — Rencontre et vie quotidienne** (se présenter, famille, émotions, météo, temps, école/travail, sorties).
  - Alphabet : **B — demander l'accord de Laura Jauvert** pour sa vidéo « Alphabet et Chiffres en LSF ». Si elle refuse ou ne répond pas : **A — Royston se filme**.
  - Associations : Val-de-Marne (94).
  - Royston ne signe pas la LSF et ne connaît pas encore de personnes sourdes ou signeuses.
- **Constats :**
  - LSF_data (GitHub `parlr/lsf-data`) : 572 vidéos de la signeuse `jauvert`, 100 `elix`, 469 `education-nationale`. Pas d'alphabet.
  - Les vidéos YouTube de Laura Jauvert (alphabet + « 300 mots du quotidien ») sont sous **licence Creative Commons de paternité (CC BY)**, d'après les informations YouTube de chaque vidéo. La licence MIT de lsf-data est celle d'Édouard Lopez (auteur du dépôt) : on cite Laura Jauvert en plus.
  - Chaîne `@jauvertlaura3387` : aucun e-mail ni lien affiché.
  - Google Drive accessible ; dossier `CODA / 1. Récaps et diapos` présent.
  - Machine : git, Node 24, npm, gh (non connecté), uv présents. **Python, make et ffmpeg absents.**
- Brouillons rédigés :
  - `docs/messages/01-laura-jauvert.md` (version longue + commentaire YouTube court)
  - `docs/messages/02-associations-94.md` (6 pistes à vérifier + message type)

### En cours
- Phase A : squelette du dépôt pas encore créé (en attente des réponses ci-dessous).

### Prochaine action
1. Royston : relire et envoyer les deux messages ; répondre aux questions en attente.
2. Claude : installer les outils, créer le squelette du dépôt (arborescence, Makefile, CI, docs), puis proposer `vocabulaire.csv` (150 à 200 mots, signeuse jauvert) avec une page de vérification.

### En attente de Royston
- Plan de la phase A : validé ?
- Dépôt GitHub `coda` : public ou privé ? Pseudo GitHub ? `gh auth login` à lancer.
- Accord pour installer Python 3.11 (via uv), make et ffmpeg (via winget).
- Alphabet : comme la vidéo est sous CC BY, peut-on l'utiliser **en la citant** si Laura ne répond pas, plutôt que de passer à A ?

### Problèmes
- Aucun contact direct trouvé pour Laura Jauvert.
- Peu d'associations sourdes clairement actives dans le 94 trouvées en ligne : coordonnées à vérifier.
