# CODA — commandes du projet. Chaque cible dit en une ligne ce qu'elle fait (`make help`).
# Le pipeline Python passe par uv (environnement isolé dans pipeline/.venv).

PY := cd pipeline && uv run python -m
WEB := cd web &&

.PHONY: help setup index check-vocab verify-vocab videos extract alphabet-candidates alphabet-segments alphabet \
        clean-poses export verify \
        eval-gloses web test test-pipeline test-web e2e lint

help: ## Affiche cette aide
	@grep -E '^[a-z0-9 -]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

setup: ## Installe tout : environnement Python, dépendances web, navigateur de test
	cd pipeline && uv sync --group extract
	$(PY) coda_pipeline.models
	$(WEB) npm ci
	$(WEB) npx playwright install chromium

# --- Phase A : vocabulaire -------------------------------------------------------------
index: ## Met à jour data/lsf_data_index.csv (liste des vidéos de LSF_data)
	$(PY) coda_pipeline.download

check-vocab: ## Contrôle data/vocabulaire.csv (gloses, vidéos existantes)
	$(PY) coda_pipeline.vocabulary

verify-vocab: ## Génère la page de validation du vocabulaire (pipeline/verify/out/)
	$(PY) coda_pipeline.vocab_page

# --- Phase B : dictionnaire de signes ----------------------------------------------------
videos: ## Télécharge les vidéos du vocabulaire et de l'alphabet (data/raw/), mesures dans reports/
	$(PY) coda_pipeline.videos
	# Alphabet et chiffres de Laura Jauvert (CC BY), format 136 = MP4 720p sans son.
	uvx yt-dlp -f 136 --write-info-json -o "data/raw/alphabet/alphabet_chiffres.%(ext)s" \
		"https://www.youtube.com/watch?v=sK3NyDGAO48"

extract: ## Extrait corps, mains et visage avec MediaPipe (data/poses_raw/, reports/extraction.json)
	$(PY) coda_pipeline.extract

alphabet-candidates: ## Découpe l'alphabet en morceaux et crée la page d'étiquetage
	$(PY) coda_pipeline.alphabet candidates

alphabet-segments: ## Transforme les étiquettes (data/alphabet_morceaux.csv) en segments
	$(PY) coda_pipeline.alphabet segments

alphabet: ## Découpe lettres et chiffres d'après data/alphabet_segments.csv
	$(PY) coda_pipeline.alphabet cut

clean-poses: ## Nettoie et normalise les poses, puis calcule le score qualité (reports/)
	$(PY) coda_pipeline.clean
	$(PY) coda_pipeline.quality

verify: ## Génère la page de vérification des signes (pipeline/verify/out/signes.html)
	$(PY) coda_pipeline.sign_page

export: ## Exporte les signes marqués « bon » vers web/public/signes/
	$(PY) coda_pipeline.export

# --- Phases suivantes (pas encore construites) -----------------------------------------

eval-gloses: ## Phase C : évaluation français -> gloses
	@echo "Phase C, pas encore construite." && exit 1

# --- Site --------------------------------------------------------------------------------
web: ## Lance le site en local (http://localhost:3000)
	$(WEB) npm run dev

# --- Qualité -------------------------------------------------------------------------------
test: test-pipeline test-web ## Lance tous les tests unitaires

test-pipeline:
	cd pipeline && uv run pytest
	$(PY) coda_pipeline.vocabulary

test-web:
	$(WEB) npm test

e2e: ## Tests de bout en bout du site (Playwright, ordinateur + téléphone)
	$(WEB) npm run test:e2e

lint: ## Vérifie le style et les types (ruff, eslint, tsc)
	cd pipeline && uv run ruff check . && uv run ruff format --check .
	$(WEB) npm run lint
	$(WEB) npm run typecheck
