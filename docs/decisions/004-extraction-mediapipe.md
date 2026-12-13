# ADR 004 — Extraction des poses avec MediaPipe

**Date :** 2026-12-13 · **Statut :** accepté (plan de la phase B validé par Royston)

## Contexte
La phase B transforme les vidéos de signes en squelettes (corps, mains, visage). La SPEC
fixe l'outil (MediaPipe Tasks) mais pas les réglages. Plusieurs choix ont été tranchés par
des mesures sur nos propres vidéos plutôt qu'au jugé.

## Mesures qui ont guidé les choix (2026-12-13)
- **Format des vidéos jauvert** (`reports/videos.json`, 194 vidéos) : toutes stockées en
  640×480 avec des **pixels non carrés** (rapport 853:640), donc affichées en 853×480 ;
  toutes à **14 images/s** ; durée de 0,86 s à 6,5 s (médiane 2,6 s).
- **Mains, mode « image » ou « vidéo »** de MediaPipe (images sans main / avec une main /
  avec deux mains) :

  | Signe | Mode image | Mode vidéo |
  |---|---|---|
  | BONJOUR (35 images) | 1 / 30 / 4 | 0 / 14 / 21 |
  | MERCI (41) | 17 / 22 / 2 | 7 / 9 / 25 |
  | TRAVAILLER (33) | 6 / 16 / 11 | 0 / 24 / 9 |
  | FAMILLE (26, plan serré) | 16 / 3 / 7 | 18 / 2 / 6 |

- **Mains sur un recadrage agrandi du haut du corps** : pas mieux que l'image entière,
  souvent moins bien (BONJOUR : 15 images sans main contre 1).

## Décision
- **Modèles figés** (version `/1/`, empreinte SHA-256 vérifiée, `pipeline/models/`) :
  pose « heavy » (la plus précise ; la lenteur ne coûte rien hors ligne), mains, visage.
- **Chaque image est remise à sa taille d'affichage** (853×480) avant MediaPipe : sinon la
  signeuse est vue écrasée de 25 % en largeur, ce qui fausse les formes de main.
- **Corps et mains en mode « vidéo »**, sur l'image entière, seuil de confiance 0,5.
- **Visage en mode « image » sur un recadrage agrandi de la tête** (SPEC § 11).
- **Mains rattachées au poignet le plus proche du squelette** plutôt qu'à l'étiquette
  gauche/droite de MediaPipe ; une main dont le poignet est à plus de 0,5 largeur d'épaules
  du poignet du squelette est rejetée (fausse main). « Gauche » et « droite » désignent les
  mains de la signeuse.
- **Coordonnées en pixels** de l'image analysée, puis repère des épaules au nettoyage :
  x et y gardent la même unité. Une donnée absente vaut NaN (`null` à l'export), jamais 0.
- **MediaPipe et OpenCV dans un groupe uv à part (`extract`)** : la CI n'en a pas besoin
  pour ses tests, qui portent sur les calculs.

## Alternatives écartées
- **HolisticLandmarker** (un seul modèle pour tout) : disponible, mais ne permet pas de
  chercher le visage sur un recadrage agrandi.
- **Recadrage du haut du corps pour les mains** : moins bon à la mesure (ci-dessus).
- **Coordonnées 0-1 de MediaPipe** : une unité en x ne vaut pas une unité en y (image
  non carrée), toutes les distances seraient faussées.

## Conséquences
- Le mode « vidéo » peut prolonger une main fantôme : le rejet par distance au poignet et
  le score qualité sont là pour la repérer, et Royston valide chaque signe.
- Les seuils marqués « à calibrer » dans `config/settings.yaml` sont fixés d'après
  `reports/extraction.json` et `reports/signes_qualite.json`.
