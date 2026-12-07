# Sources et licences des données

Chaque donnée utilisée par CODA est listée ici avec sa source et sa licence (règle 8 de `CLAUDE.md`).

## 1. Vidéos de signes — Laura Jauvert (via lsf-data)

| | |
|---|---|
| Signeuse | **Laura Jauvert** — chaîne YouTube « jauvert laura » : https://www.youtube.com/@jauvertlaura3387 |
| Vidéos d'origine | « Apprendre 300 mots du quotidien en LSF » [partie 1](https://www.youtube.com/watch?v=rz3jw0_XXoc) et [partie 2](https://www.youtube.com/watch?v=DbTKAbY-i0A), et les autres vidéos listées dans le README de lsf-data |
| Licence d'origine | **Creative Commons Attribution** (« Licence de paternité Creative Commons (réutilisation autorisée) » affichée par YouTube, vérifié le 2026-12-08). Obligation : citer l'autrice. |
| Découpage mot par mot | [parlr/lsf-data](https://github.com/parlr/lsf-data), dossier `videos/jauvert/`, 572 vidéos. Code et organisation : licence MIT, © 2017 Édouard Lopez. |
| Format constaté | `.webm`, 853×480 (mesuré sur 5 vidéos le 2026-12-08). Images par seconde : à mesurer en phase B. |
| Utilisation dans CODA | extraction de points clés (pose, mains, visage) avec MediaPipe ; **aucune image de la vidéo n'est publiée**, seulement les squelettes. |
| Index | `data/lsf_data_index.csv`, généré par `make index` (API GitHub, branche `master`). |

**Crédit affiché sur le site et dans le README :** « Merci à Laura Jauvert, dont les vidéos LSF sont la source des signes de CODA. »
Décision de Royston (2026-12-08) : on la cite et on la remercie, sans attendre de réponse de sa part (voir `docs/decisions/003-alphabet.md`).

## 2. Alphabet signé (A–Z) — Laura Jauvert

| | |
|---|---|
| Vidéo | « Alphabet et Chiffres en LSF » : https://www.youtube.com/watch?v=sK3NyDGAO48 (publiée le 2015-03-07, 3 min 03) |
| Licence | Creative Commons Attribution (même mention YouTube, vérifiée le 2026-12-08) |
| Statut | à découper en lettres en phase B |

## 3. Autres signeurs de lsf-data (non utilisés pour l'instant)
- `elix` (100 vidéos) et `education-nationale` (469 vidéos) : licences d'origine **non vérifiées**. À vérifier avant toute utilisation.

## 4. Corpus de recherche (V2, pas encore utilisés)
Voir `docs/SPEC.md` § 2.2. Les corpus CC BY-NC-SA rendront CODA non commercialisable.
