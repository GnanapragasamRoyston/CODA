# Architecture de CODA

## Vue d'ensemble

```mermaid
flowchart TB
  subgraph P["pipeline/ — hors ligne, une fois"]
    direction LR
    LSF[(LSF_data<br/>vidéos .webm)] --> IDX[download : index des vidéos]
    IDX --> VOC[vocabulaire.csv<br/>validé par Royston]
    VOC --> DL[téléchargement]
    DL --> MP[MediaPipe Tasks<br/>pose, mains, visage]
    MP --> CL[nettoyage<br/>découpe, lissage, trous, fausses mains]
    CL --> NO[normalisation<br/>repère épaules, échelle]
    NO --> Q[score qualité]
    Q --> VER[page de vérification<br/>bon / à refaire]
    VER --> EXP[export JSON compressé]
  end

  subgraph W["web/ — Next.js sur Vercel"]
    direction LR
    TXT[phrase] --> API["/api/gloses (serveur)<br/>Gemini Flash, vocabulaire imposé"]
    API --> GL[gloses validées par schéma]
    GL --> DICO[dictionnaire / épellation]
    DICO --> PLAY[lecteur Canvas 2D<br/>transitions interpolées]
  end

  EXP -->|web/public/signes/GLOSE.json| DICO
```

- **V1.5** : webcam → MediaPipe dans le navigateur → comparaison au signe de référence (alignement temporel) → note et conseils. Aucune image ne quitte le navigateur.
- **V2** : gloses → modèle génératif exporté en ONNX → poses générées, jouées par le même lecteur.

## État actuel (phase A)

| Brique | Fichier | État |
|---|---|---|
| Index des vidéos LSF_data | `pipeline/src/coda_pipeline/download.py` → `data/lsf_data_index.csv` | ✅ |
| Contrôle du vocabulaire | `pipeline/src/coda_pipeline/vocabulary.py` | ✅ |
| Page de validation du vocabulaire | `pipeline/src/coda_pipeline/vocab_page.py` | ✅ |
| Site (accueil provisoire) | `web/app/page.tsx` | ✅ |
| CI | `.github/workflows/ci-pipeline.yml`, `ci-web.yml` | ✅ |
| Extraction, nettoyage, export | phase B | — |
| `/api/gloses`, lecteur | phases C et D | — |

## Conventions
- **Glose** : ASCII majuscule, mots séparés par des tirets (`CA-VA`, `S-IL-VOUS-PLAIT`). Elle sert de nom de fichier côté web. Voir [ADR 002](decisions/002-theme-et-vocabulaire.md).
- **Coordonnées** (phase B) : origine au milieu des épaules, unité = largeur d'épaules ; main absente = `null`.
- Choix d'outillage : [ADR 001](decisions/001-pile-technique.md).
