# JOURNAL — CODA

La session suivante lit ce fichier en premier. Entrées les plus récentes en haut.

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
