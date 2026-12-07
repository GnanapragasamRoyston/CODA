# ADR 003 — Source de l'alphabet signé (A–Z)

**Date :** 2026-12-08 · **Statut :** accepté (Royston)

## Contexte
LSF_data ne contient pas l'alphabet. Sans lui, impossible d'épeler un prénom ou un mot absent du dictionnaire (SPEC § 2.1, règle 7).

## Options présentées
- **A.** Royston se filme en train d'épeler. Problème : il ne signe pas, et aucun signeur ne peut encore vérifier.
- **B.** Vidéo « Alphabet et Chiffres en LSF » de Laura Jauvert. Même signeuse que tout le dictionnaire, donc cohérence visuelle parfaite.
- **C.** Chercher une autre source libre, sans garantie.

## Constat
Les vidéos YouTube de Laura Jauvert, dont l'alphabet, affichent la « Licence de paternité Creative Commons (réutilisation autorisée) » (vérifié le 2026-12-08). La réutilisation est permise **à condition de la citer**.

## Décision (Royston)
- **Option B**, avec la vidéo https://www.youtube.com/watch?v=sK3NyDGAO48.
- On **ne demande pas son accord pour l'instant** : CODA reste un projet étudiant non commercial, et la licence le permet. On la **cite et on la remercie** partout (site, README, `data/SOURCES.md`).
- Un brouillon de message est prêt (`docs/messages/01-laura-jauvert.md`) si Royston souhaite lui écrire plus tard.

## Conséquences
- Phase B : découper la vidéo en 26 lettres (repérage des débuts et fins), puis les traiter comme les autres signes.
- Si Laura Jauvert demandait un jour le retrait : option A, vérifiée par des signeurs des associations contactées.
