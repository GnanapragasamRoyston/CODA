# CODA

> *Child of Deaf Adults* : l'enfant entendant de parents sourds, qui fait le lien entre deux langues.

**CODA traduit une phrase écrite en français en langue des signes française (LSF), signée par un squelette animé dans le navigateur.**

🚧 **Prototype en construction — phase A (démarrage).** Rien n'est encore en ligne.

## Ce que CODA est, et n'est pas
- Un **prototype** sur un thème précis : *rencontre et vie quotidienne*, environ 200 signes.
- Les signes viennent **uniquement de vidéos de vraies signeuses**, jamais d'une IA d'image ou de vidéo.
- La LSF a sa propre grammaire : ce n'est pas du « français signé ». L'usage de l'espace, du regard et des expressions du visage dépasse ce prototype.
- Ce n'est **pas** un traducteur universel, ni un remplaçant des interprètes.

## Comment ça marche (cible V1)
```mermaid
flowchart LR
  A[Phrase en français] --> B["/api/gloses<br/>(LLM contraint au vocabulaire)"]
  B --> C[Gloses LSF]
  C --> D[Dictionnaire de signes<br/>ou épellation]
  D --> E[Lecteur Canvas 2D<br/>transitions animées]
  V[Vidéos de signeuses] --> M[MediaPipe : poses, mains, visage] --> N[Nettoyage + vérification] --> D
```
Détails : [docs/architecture.md](docs/architecture.md). Cahier des charges : [docs/SPEC.md](docs/SPEC.md).

## Démarrer
Prérequis : [uv](https://docs.astral.sh/uv/), Node 24, `make`.
```bash
make setup         # environnement Python + dépendances web + navigateur de test
make test          # tests Python + contrôle du vocabulaire + tests web
make lint          # ruff, eslint, tsc
make web           # site en local sur http://localhost:3000
make verify-vocab  # page de validation du vocabulaire
```

## Résultats
Aucun chiffre pour l'instant. Toute métrique affichée ici viendra d'un fichier de `reports/`.

## Sources, licences et remerciements
- **Merci à Laura Jauvert**, dont les vidéos LSF (licence Creative Commons Attribution) sont la source de tous les signes de CODA.
- Vidéos découpées par le projet [parlr/lsf-data](https://github.com/parlr/lsf-data) (Édouard Lopez, licence MIT).
- Détail par source : [data/SOURCES.md](data/SOURCES.md).

⚠️ **Usage non commercial.** En V2, CODA s'appuiera sur des corpus de recherche sous licence CC BY-NC-SA (par exemple Dicta-Sign-LSF-v2). CODA ne pourra donc pas être vendu.

## Organisation
| Dossier | Contenu |
|---|---|
| `pipeline/` | Python : vidéos → poses → signes, pages de vérification |
| `web/` | Next.js : traduction, lecteur d'animation |
| `eval/` | phrases de test, évaluation des gloses |
| `training/` | V2 : modèle génératif |
| `data/` | vocabulaire, index des vidéos, sources |
| `docs/` | spécification, architecture, décisions (ADR), journal, apprentissages |

Projet portfolio de Royston Gnanapragasam (EFREI, Big Data & ML).
