"""Page d'étiquetage des morceaux de la vidéo de l'alphabet et des chiffres.

Chaque morceau candidat tourne en boucle, zoomé sur les mains. Royston choisit ce qu'il
montre (A à Z, 0 à 10, ou « rien » pour une transition) en le comparant à un tableau de
l'alphabet LSF : comparer des formes de main ne demande pas de savoir signer. Les choix
sont gardés dans le navigateur et exportés en CSV vers data/alphabet_morceaux.csv.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from coda_pipeline.alphabet import LETTERS, NOTHING, NUMBERS
from coda_pipeline.download import REPO_ROOT
from coda_pipeline.extract import ALPHABET_VIDEO, LEFT_SHOULDER, RIGHT_SHOULDER, RawPoses

DEFAULT_OUT = REPO_ROOT / "pipeline" / "verify" / "out" / "alphabet.html"
LABELS = [NOTHING, *LETTERS, *NUMBERS]


def hand_box(raw: RawPoses, start_s: float, end_s: float) -> list[int]:
    """Carré (x0, y0, x1, y1) en pixels qui contient les mains levées pendant le morceau."""
    start = max(0, round(start_s * raw.fps))
    end = max(start + 1, round(end_s * raw.fps))
    left_sh = raw.pose[start:end, LEFT_SHOULDER, :2]
    right_sh = raw.pose[start:end, RIGHT_SHOULDER, :2]
    width = float(np.nanmedian(np.linalg.norm(left_sh - right_sh, axis=1)))
    shoulders = np.nanmedian((left_sh + right_sh) / 2, axis=0)
    points = []
    for hand in (raw.left[start:end], raw.right[start:end]):
        # Une main au repos (poignet sous les épaules) agrandirait le cadre pour rien.
        raised = hand[:, 0, 1] < shoulders[1] + width
        points.append(hand[raised, :, :2].reshape(-1, 2))
    points = np.concatenate(points)
    points = points[~np.isnan(points[:, 0])]
    if len(points) == 0:  # aucune main vue : cadre sur le haut du corps
        center, side = shoulders, 2.5 * width
    else:
        low, high = points.min(axis=0), points.max(axis=0)
        center = (low + high) / 2
        side = max(1.25 * float((high - low).max()), 1.2 * width)
    x0, y0 = center - side / 2
    return [round(x0), round(y0), round(x0 + side), round(y0 + side)]


def _safe_json(data) -> str:
    """JSON qu'on peut poser dans une balise <script> sans la refermer par accident."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_alphabet_page(cards: list[dict], video_src: str) -> str:
    return (
        PAGE_TEMPLATE.replace("__DATA__", _safe_json(cards))
        .replace("__LABELS__", _safe_json(LABELS))
        .replace("__VIDEO__", _safe_json(video_src))
    )


def write_alphabet_page(pieces, raw: RawPoses, out: Path = DEFAULT_OUT) -> Path:
    cards = [
        {
            "id": p.id,
            "debut_s": p.debut_s,
            "fin_s": p.fin_s,
            "etiquette": p.etiquette,
            "box": hand_box(raw, p.debut_s, p.fin_s),
        }
        for p in pieces
    ]
    # Chemin relatif : la page s'ouvre en file:// et lit la vidéo locale, sans serveur.
    video_src = Path(os.path.relpath(ALPHABET_VIDEO, out.parent)).as_posix()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_alphabet_page(cards, video_src), encoding="utf-8")
    return out


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CODA — étiquetage de l'alphabet</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 0; background: #f6f6f4; color: #1d1d1b; }
  header { position: sticky; top: 0; background: #1d1d1b; color: #fff; padding: 10px 20px;
           display: flex; gap: 14px; align-items: center; flex-wrap: wrap; z-index: 2; }
  header h1 { font-size: 18px; margin: 0; }
  header button { padding: 5px 12px; cursor: pointer; }
  .help { padding: 10px 20px; max-width: 900px; line-height: 1.45; }
  main { padding: 0 20px 60px; display: grid; gap: 12px;
         grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); }
  .card { background: #fff; border-radius: 10px; padding: 10px; border: 3px solid #fff; }
  .card.done { border-color: #2e7d32; }
  .card.nothing { border-color: #bbb; }
  video { display: none; }
  canvas { width: 210px; height: 210px; background: #000; border-radius: 6px; display: block; }
  .meta { font-size: 13px; color: #555; margin: 6px 0; }
  select { font-size: 16px; padding: 3px; width: 100%; }
</style>
</head>
<body>
<header>
  <h1>CODA — étiquetage de l'alphabet et des chiffres</h1>
  <span id="count"></span>
  <button id="export">Exporter alphabet_morceaux.csv</button>
</header>
<div class="help">
  <p>La vidéo « Alphabet et Chiffres en LSF » de Laura Jauvert est découpée en morceaux
  <b>plus nombreux que les lettres</b> : chaque lettre tombe entière dans au moins un
  morceau. Ouvre à côté un tableau de l'alphabet LSF (cherche « alphabet LSF
  dactylologie ») et des chiffres LSF de 0 à 10.</p>
  <p>Pour chaque morceau, choisis <b>ce que montre la main</b>, ou <b>rien</b> si c'est
  une transition. Une lettre coupée sur deux morceaux voisins : mets la même lettre aux
  deux, ils seront réunis. En cas de doute, laisse vide : on ne devine pas.</p>
  <p>À la fin, clique sur « Exporter » et dépose le fichier dans <code>data/</code>.</p>
</div>
<main id="cards"></main>
<script id="data" type="application/json">__DATA__</script>
<script id="labels" type="application/json">__LABELS__</script>
<script>
const PIECES = JSON.parse(document.getElementById("data").textContent);
const LABELS = JSON.parse(document.getElementById("labels").textContent);
const VIDEO = __VIDEO__;
const KEY = "coda-alphabet-etiquettes";
const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
// Les étiquettes déjà dans le CSV servent de point de départ.
for (const p of PIECES) if (!(p.id in saved) && p.etiquette) saved[p.id] = p.etiquette;

const players = [];
const container = document.getElementById("cards");
for (const p of PIECES) {
  const el = document.createElement("article");
  el.className = "card";
  el.innerHTML = `<video muted playsinline preload="none" loop></video>
    <canvas width="210" height="210"></canvas><p class="meta"></p><select></select>`;
  el.querySelector(".meta").textContent =
    `morceau ${p.id} · ${p.debut_s.toFixed(1)} – ${p.fin_s.toFixed(1)} s`;
  const select = el.querySelector("select");
  select.setAttribute("aria-label", "Ce que montre le morceau " + p.id);
  for (const label of ["", ...LABELS]) {
    const option = document.createElement("option");
    option.value = label;
    option.textContent = label === "" ? "— à choisir —" : label;
    select.appendChild(option);
  }
  const apply = () => {
    select.value = saved[p.id] || "";
    el.classList.toggle("done", !!saved[p.id] && saved[p.id] !== "rien");
    el.classList.toggle("nothing", saved[p.id] === "rien");
  };
  select.addEventListener("change", () => {
    saved[p.id] = select.value;
    localStorage.setItem(KEY, JSON.stringify(saved));
    apply();
    updateCount();
  });
  apply();
  const video = el.querySelector("video");
  // #t=début seulement : avec #t=début,fin le navigateur se met en pause à la fin.
  video.dataset.src = VIDEO + "#t=" + p.debut_s;
  container.appendChild(el);
  players.push({ el, video, canvas: el.querySelector("canvas"), piece: p, visible: false });
}

// Seuls les morceaux visibles lisent la vidéo : 60 lecteurs à la fois saturent le navigateur.
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    const pl = players.find((x) => x.el === entry.target);
    pl.visible = entry.isIntersecting;
    if (pl.visible) {
      if (!pl.video.src) pl.video.src = pl.video.dataset.src;
      pl.video.play().catch(() => {});
    } else {
      pl.video.pause();
    }
  }
}, { rootMargin: "200px" });
players.forEach((pl) => observer.observe(pl.el));

function tick() {
  for (const pl of players) {
    if (!pl.visible) continue;
    const v = pl.video, p = pl.piece;
    if (v.currentTime >= p.fin_s || v.currentTime < p.debut_s - 0.05) v.currentTime = p.debut_s;
    if (v.paused && v.readyState >= 2) v.play().catch(() => {});
    if (v.readyState >= 2) {
      const [x0, y0, x1, y1] = p.box, c = pl.canvas, ctx = c.getContext("2d");
      ctx.fillRect(0, 0, c.width, c.height);
      ctx.drawImage(v, x0, y0, x1 - x0, y1 - y0, 0, 0, c.width, c.height);
    }
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

function updateCount() {
  const done = PIECES.filter((p) => saved[p.id]).length;
  document.getElementById("count").textContent = `${done} / ${PIECES.length} morceaux`;
}
updateCount();

document.getElementById("export").addEventListener("click", () => {
  const rows = ["id,debut_s,fin_s,etiquette"];
  for (const p of PIECES) rows.push([p.id, p.debut_s, p.fin_s, saved[p.id] || ""].join(","));
  const blob = new Blob([rows.join("\\n") + "\\n"], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "alphabet_morceaux.csv";
  a.click();
});
</script>
</body>
</html>
"""
