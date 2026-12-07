# ADR 001 — Pile technique et outillage

**Date :** 2026-12-08 · **Statut :** accepté

## Contexte
La SPEC fixe le langage (Python 3.11+, Next.js) mais pas l'outillage. Royston travaille sous Windows ; la CI tourne sous Linux. Budget : 0 €.

## Décision
- **Python 3.12 géré par uv** : uv installe Python lui-même (aucune installation système), crée l'environnement `pipeline/.venv` et verrouille les versions (`uv.lock`). 3.12 plutôt que 3.13 : MediaPipe est plus sûr sur 3.12 (la SPEC signale des pièges avec 3.13).
- **Next.js 16 (App Router, TypeScript, Tailwind 4)**, Vitest + Testing Library pour les tests unitaires, Playwright (ordinateur + téléphone) pour les tests de bout en bout, sur la version de production (build + start).
- **Index des vidéos commité** (`data/lsf_data_index.csv`) : la validation du vocabulaire tourne en CI sans réseau et sans télécharger 1 141 vidéos.
- **Bibliothèque standard seulement** pour la phase A (urllib, csv) : aucune dépendance d'exécution tant qu'on n'en a pas besoin.
- **Makefile** comme point d'entrée unique, qui appelle `uv run` et `npm`.

## Alternatives écartées
- **pip + venv** : pas de verrou de versions, installation de Python à la main sous Windows.
- **Poetry** : plus lent, et uv fait aussi l'installation de Python.
- **Jest** : configuration plus lourde que Vitest avec TypeScript et ESM.

## Conséquences
- `make` n'est pas installé sur la machine de Royston : les commandes `uv run …` et `npm …` du Makefile peuvent être lancées à la main en attendant.
