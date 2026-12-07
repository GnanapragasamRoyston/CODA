# ADR 002 — Thème, vocabulaire et format des gloses

**Date :** 2026-12-08 · **Statut :** accepté — thème choisi par Royston ; liste de 194 mots validée par Royston le 2026-12-08 (`data/validation_vocabulaire.csv` : 194 « garder », aucun ajout)

## Contexte
CODA est un prototype sur un domaine précis, de 150 à 200 signes (SPEC § 1). LSF_data contient 572 vidéos de la signeuse Jauvert, 100 d'Elix et 469 de l'Éducation nationale.

## Options présentées
| Option | Couverture avec la seule signeuse Jauvert |
|---|---|
| **A. Rencontre et vie quotidienne** | 150 à 200 mots sans mélanger les signeurs |
| B. Sorties et déplacements | plus étroit, il aurait fallu élargir |
| C. Au café / restaurant | trop petit pour atteindre 150 mots |

## Décision
- **Thème A**, choisi par Royston.
- **Une seule signeuse : Jauvert**, pour la cohérence visuelle (même corps, même cadrage, même style).
- Proposition de **194 mots** en 16 catégories (`data/vocabulaire.csv`), validée par `make check-vocab` (chaque vidéo existe).
- **Format des gloses : ASCII majuscule, tirets** (`CA-VA`, `GRAND-MERE`). La glose sert de nom de fichier côté web (`web/public/signes/<GLOSE>.json`) : pas d'accent ni d'espace, pour éviter les soucis d'encodage entre Windows, Linux et les URL.

## Limites connues de la liste
- Pas de signe « je » ni « nom » dans LSF_data : on utilise `MOI` et `PRENOM` + épellation.
- Certaines vidéos couvrent plusieurs mots (« lui, elle », « donner, rendre ») : une seule glose est retenue.
- LSF_data contient « fille » et « fille (la) » sans dire lequel est « la fille » (enfant) et lequel est « une fille » : seul « fille » est retenu, à vérifier par un signeur.
- Royston ne signe pas : sa validation porte sur **l'intérêt des mots**, pas sur la justesse des signes. La justesse sera vérifiée par des signeurs (phase F).
