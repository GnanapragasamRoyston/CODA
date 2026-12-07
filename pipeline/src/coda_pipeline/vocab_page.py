"""Page locale pour que Royston valide le vocabulaire proposé.

Une carte par mot : la vidéo source (servie par GitHub, rien n'est téléchargé),
la glose, « garder / retirer » et un commentaire. Les choix sont gardés dans le
navigateur (localStorage) et exportés en CSV, que Royston dépose ensuite dans data/.
Page statique sans serveur : un simple double-clic suffit pour l'ouvrir.
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path
from urllib.parse import quote

from coda_pipeline.download import DEFAULT_INDEX, REPO_ROOT, read_index
from coda_pipeline.vocabulary import (
    DEFAULT_VOCABULARY,
    VocabularyRow,
    load_vocabulary,
    validate_vocabulary,
)

RAW_BASE = "https://raw.githubusercontent.com/parlr/lsf-data/master/"
DEFAULT_OUT = REPO_ROOT / "pipeline" / "verify" / "out" / "vocabulaire.html"


def video_url(path: str) -> str:
    # On encode chaque segment : les noms contiennent des accents, espaces, « ? », « · ».
    return RAW_BASE + "/".join(quote(part, safe="") for part in path.split("/"))


def _card(r: VocabularyRow) -> str:
    e = html.escape
    return f"""
    <article class="card" data-glose="{e(r.glose)}" data-mot="{e(r.mot)}">
      <video src="{e(video_url(r.fichier))}#t=0.8" preload="metadata" controls loop muted
             playsinline></video>
      <h3>{e(r.mot)}</h3>
      <p class="gloss">{e(r.glose)}</p>
      <div class="choice">
        <label><input type="radio" name="{e(r.glose)}" value="garder"> Garder</label>
        <label><input type="radio" name="{e(r.glose)}" value="retirer"> Retirer</label>
      </div>
      <input class="comment" type="text" placeholder="Commentaire (facultatif)"
             aria-label="Commentaire pour {e(r.mot)}">
    </article>"""


def render_vocabulary_page(rows: list[VocabularyRow]) -> str:
    # Regroupement par catégorie dans l'ordre de première apparition. (itertools.groupby
    # ne regrouperait que les lignes voisines : un mot ajouté en fin de CSV créerait
    # une deuxième section pour la même catégorie.)
    by_category: dict[str, list[VocabularyRow]] = {}
    for r in rows:
        by_category.setdefault(r.categorie, []).append(r)

    sections = []
    for category, group in by_category.items():
        cards = "".join(_card(r) for r in group)
        sections.append(
            f'<section><h2>{html.escape(category)}</h2><div class="grid">{cards}</div></section>'
        )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CODA — validation du vocabulaire</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; background: #f6f6f4; color: #1d1d1b; }}
  header {{ position: sticky; top: 0; background: #1d1d1b; color: #fff; padding: 12px 20px;
           display: flex; gap: 16px; align-items: center; flex-wrap: wrap; z-index: 1; }}
  header h1 {{ font-size: 18px; margin: 0; }}
  header button {{ font-size: 15px; padding: 6px 14px; cursor: pointer; }}
  main {{ padding: 0 20px 60px; }}
  h2 {{ margin-top: 32px; text-transform: capitalize; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
          gap: 14px; }}
  .card {{ background: #fff; border-radius: 10px; padding: 10px; border: 3px solid transparent; }}
  .card.garder {{ border-color: #2e7d32; }}
  .card.retirer {{ border-color: #c62828; opacity: .6; }}
  .card video {{ width: 100%; border-radius: 6px; background: #ddd; aspect-ratio: 4 / 3; }}
  .card h3 {{ margin: 8px 0 0; font-size: 17px; }}
  .gloss {{ margin: 2px 0 8px; font-family: monospace; color: #555; }}
  .choice {{ display: flex; gap: 14px; }}
  .comment {{ width: 100%; box-sizing: border-box; margin-top: 8px; padding: 4px; }}
  .help {{ background: #fff; padding: 12px 16px; border-radius: 10px; margin-top: 16px; }}
</style>
</head>
<body>
<header>
  <h1>CODA — vocabulaire proposé : {len(rows)} mots</h1>
  <span id="counter"></span>
  <button id="all-keep" type="button">Tout ce qui reste → garder</button>
  <button id="export" type="button">Exporter mes choix (CSV)</button>
</header>
<main>
  <div class="help">
    <p><strong>Ce qu'on te demande :</strong> est-ce que ce mot a sa place dans le thème
    « Rencontre et vie quotidienne » ? Tu ne juges pas la justesse du signe (ce sera le rôle des
    signeurs) : seulement l'intérêt du mot. Cible : 150 à 200 mots.</p>
    <p>Clique sur une vidéo pour la lancer. Tes choix sont gardés dans ce navigateur. À la fin,
    « Exporter » télécharge <code>validation_vocabulaire.csv</code> : envoie-le à Claude
    (ou dépose-le dans <code>data/</code>). Mots à ajouter : écris-les dans le champ ci-dessous.</p>
    <input id="additions" class="comment" type="text"
           placeholder="Mots à ajouter, séparés par des virgules" aria-label="Mots à ajouter">
  </div>
  {"".join(sections)}
</main>
<script>
  const KEY = "coda-vocabulaire";
  const saved = JSON.parse(localStorage.getItem(KEY) || "{{}}");
  const cards = [...document.querySelectorAll(".card")];
  const additions = document.getElementById("additions");
  additions.value = saved.__additions__ || "";

  function save() {{
    const state = {{ __additions__: additions.value }};
    for (const c of cards) {{
      const checked = c.querySelector("input[type=radio]:checked");
      state[c.dataset.glose] = {{ decision: checked ? checked.value : "",
                                 comment: c.querySelector(".comment").value }};
      c.className = "card " + (checked ? checked.value : "");
    }}
    localStorage.setItem(KEY, JSON.stringify(state));
    const kept = cards.filter(c => c.classList.contains("garder")).length;
    const removed = cards.filter(c => c.classList.contains("retirer")).length;
    document.getElementById("counter").textContent =
      `gardés : ${{kept}} · retirés : ${{removed}} · à voir : ${{cards.length - kept - removed}}`;
  }}

  for (const c of cards) {{
    const s = saved[c.dataset.glose];
    if (s) {{
      // Une valeur sauvegardée inconnue (ancienne version de la page) est ignorée
      // au lieu de planter tout le script.
      const radio = c.querySelector(`input[type=radio][value="${{s.decision}}"]`);
      if (s.decision && radio) radio.checked = true;
      c.querySelector(".comment").value = s.comment || "";
    }}
    c.addEventListener("input", save);
  }}
  additions.addEventListener("input", save);

  document.getElementById("all-keep").addEventListener("click", () => {{
    for (const c of cards) {{
      if (!c.querySelector("input[type=radio]:checked"))
        c.querySelector("input[value=garder]").checked = true;
    }}
    save();
  }});

  document.getElementById("export").addEventListener("click", () => {{
    const q = v => '"' + String(v).replaceAll('"', '""') + '"';
    const lines = ["glose,mot,decision,commentaire"];
    for (const c of cards) {{
      const checked = c.querySelector("input[type=radio]:checked");
      lines.push([c.dataset.glose, c.dataset.mot, checked ? checked.value : "",
                  c.querySelector(".comment").value].map(q).join(","));
    }}
    lines.push([q("__AJOUTS__"), q(""), q(""), q(additions.value)].join(","));
    const blob = new Blob(["\\ufeff" + lines.join("\\n")], {{ type: "text/csv" }});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "validation_vocabulaire.csv";
    a.click();
  }});
  save();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère la page de validation du vocabulaire.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows (voir vocabulary.main)

    rows = load_vocabulary(args.vocabulary)
    # La glose sert de clé dans la page (boutons, sauvegarde) : on refuse un vocabulaire
    # invalide plutôt que de produire une page où deux mots partagent leurs choix.
    errors = validate_vocabulary(rows, read_index(args.index))
    if errors:
        for error in errors:
            print(f"ERREUR {error}")
        print("Page non générée : corrige data/vocabulaire.csv (make check-vocab).")
        sys.exit(1)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_vocabulary_page(rows), encoding="utf-8")
    print(f"{len(rows)} mots -> {args.out}")


if __name__ == "__main__":
    main()
