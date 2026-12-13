"""Page de vérification des signes : vidéo source et squelette côte à côte.

Pour chaque signe, Royston regarde si le squelette reproduit fidèlement la vidéo de la
signeuse, puis choisit « bon » ou « à refaire ». Il ne juge pas la LSF elle-même (les
signes viennent d'une vraie signeuse) : il juge l'extraction.

- Le squelette suit l'horloge de la vidéo : ils restent synchronisés, même au ralenti.
- On montre exactement ce qui sera exporté (même fonction to_frames que l'export).
- Signes douteux d'abord (ordre du score qualité).
- Page statique sans serveur ; choix gardés dans le navigateur (localStorage), exportés en
  CSV vers data/verification.csv. Les décisions déjà dans ce fichier sont pré-remplies.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from coda_pipeline.clean import DEFAULT_CLEAN_DIR, load_clean
from coda_pipeline.download import REPO_ROOT
from coda_pipeline.export import (
    DEFAULT_VERIFICATION,
    FACE_POINTS,
    FACE_REGIONS,
    metas_from_vocabulary,
    to_frames,
)
from coda_pipeline.quality import DEFAULT_REPORT as DEFAULT_QUALITY_REPORT
from coda_pipeline.vocab_page import video_url
from coda_pipeline.vocabulary import DEFAULT_VOCABULARY, load_vocabulary

DEFAULT_OUT = REPO_ROOT / "pipeline" / "verify" / "out" / "signes.html"
# Arrondi plus fort que l'export (3 décimales) : la page contient tous les signes d'un
# coup, et 0,01 largeur d'épaules (2 à 3 pixels) suffit largement pour juger à l'œil.
PAGE_DECIMALS = 2


@dataclass
class SignCard:
    glose: str
    mot: str
    alerts: list[str]
    video_url: str
    start_s: float  # passage de la vidéo qui correspond au squelette (après découpe)
    end_s: float
    fps: float
    frames: list[dict]
    status: str = ""
    comment: str = ""
    # Repère du signe (pixels de la vidéo) : pour dessiner le squelette par-dessus.
    origin: tuple[float, float] = (0.0, 0.0)
    scale: float = 1.0
    image_size: tuple[int, int] = (0, 0)


def read_previous(path: Path) -> dict[str, tuple[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {r["glose"]: (r["statut"], r.get("commentaire", "")) for r in csv.DictReader(f)}


def _safe_json(data) -> str:
    # Dans un <script>, « </script> » fermerait la balise : on encode <, > et &.
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_sign_page(cards: list[SignCard]) -> str:
    # Régions du visage : positions dans la liste des points exportés (pour le dessin).
    face_regions = {
        name: [FACE_POINTS.index(i) for i in indices] for name, indices in FACE_REGIONS.items()
    }
    return (
        PAGE_TEMPLATE.replace("__DATA__", _safe_json([asdict(c) for c in cards]))
        .replace("__FACE_REGIONS__", _safe_json(face_regions))
        .replace("__TOTAL__", str(len(cards)))
    )


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CODA — vérification des signes</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 0; background: #f6f6f4; color: #1d1d1b; }
  header { position: sticky; top: 0; background: #1d1d1b; color: #fff; padding: 10px 20px;
           display: flex; gap: 14px; align-items: center; flex-wrap: wrap; z-index: 2; }
  header h1 { font-size: 18px; margin: 0; }
  header button, header label { font-size: 14px; }
  header button { padding: 5px 12px; cursor: pointer; }
  .help { padding: 10px 20px; max-width: 900px; line-height: 1.45; }
  main { padding: 0 20px 60px; display: grid; gap: 16px;
         grid-template-columns: repeat(auto-fill, minmax(700px, 1fr)); }
  .card { background: #fff; border-radius: 10px; padding: 12px; border: 3px solid transparent; }
  .card.bon { border-color: #2e7d32; } .card.refaire { border-color: #c62828; }
  .media { display: flex; gap: 8px; }
  video { display: none; }  /* la vidéo est dessinée, zoomée, dans le premier canvas */
  figure { margin: 0; } figcaption { font-size: 12px; color: #666; text-align: center; }
  canvas { width: 330px; height: 300px; background: #fafaf7; border: 1px solid #ddd;
           border-radius: 6px; }
  h3 { margin: 8px 0 2px; } .gloss { color: #555; font-family: monospace; margin: 0; }
  .alerts { color: #b26a00; margin: 6px 0; padding-left: 18px; font-size: 14px; }
  .choice { display: flex; gap: 16px; margin: 6px 0; }
  .comment { width: 100%; box-sizing: border-box; padding: 5px; }
  .legend span { display: inline-block; margin-right: 12px; font-size: 13px; }
  .hidden { display: none; }
</style>
</head>
<body>
<header>
  <h1>CODA — vérification des signes</h1>
  <span id="count"></span>
  <label>Vitesse
    <select id="speed"><option value="1">1×</option><option value="0.5">0,5×</option>
    <option value="0.25">0,25×</option></select></label>
  <label><input type="checkbox" id="todo"> seulement les signes pas encore vérifiés</label>
  <button id="export">Exporter verification.csv</button>
</header>
<div class="help">
  <p>Pour chaque signe : <b>à gauche, la vidéo zoomée avec le squelette dessiné par-dessus</b> ;
  <b>à droite, le squelette seul</b>, synchronisés. À gauche, regarde si les traits tombent
  bien sur les doigts et les bras ; à droite, si le geste reste compréhensible sans la vidéo
  (forme et trajet des mains, début et fin du signe). Une main qui disparaît = main non
  détectée sur ces images. Choisis <b>bon</b> ou <b>à refaire</b>, avec un commentaire si besoin.
  Les signes qui ont des alertes sont en premier. Tes choix sont gardés dans ce navigateur ;
  à la fin, clique sur « Exporter » et dépose le fichier dans <code>data/</code>.</p>
  <p class="legend"><span style="color:#1e88e5">■ main gauche de la signeuse</span>
  <span style="color:#f4511e">■ main droite de la signeuse</span>
  <span style="color:#555">■ corps</span><span style="color:#8e24aa">■ visage</span></p>
</div>
<main id="cards"></main>
<script id="data" type="application/json">__DATA__</script>
<script id="face" type="application/json">__FACE_REGIONS__</script>
<script>
const SIGNS = JSON.parse(document.getElementById("data").textContent);
const FACE = JSON.parse(document.getElementById("face").textContent);
const TOTAL = __TOTAL__;
const KEY = "coda-verification-signes";
const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
for (const s of SIGNS) {
  // Le navigateur garde les choix les plus récents ; sinon, ceux de verification.csv.
  if (!saved[s.glose] && s.status) saved[s.glose] = { status: s.status, comment: s.comment };
}
const save = () => { localStorage.setItem(KEY, JSON.stringify(saved)); updateCount(); };

// Points du corps exportés : 0 nez, 1-2 épaules, 3-4 coudes, 5-6 poignets, 7-8 hanches.
const BODY = [[1, 2], [1, 3], [3, 5], [2, 4], [4, 6], [1, 7], [2, 8], [7, 8]];
const HAND = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10],
              [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [0, 17],
              [17, 18], [18, 19], [19, 20]];

// Cadre affiché, en largeurs d'épaules autour du milieu des épaules : le haut du corps.
const BOX = { x0: -2.2, x1: 2.2, y0: -1.7, y1: 2.3 };

// video = null : squelette seul ; sinon la vidéo est dessinée dessous, au même zoom,
// pour voir d'un coup d'œil si les traits tombent bien sur les doigts.
function draw(canvas, frame, s, video) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height, k = w / (BOX.x1 - BOX.x0);
  const px = (p) => [(p[0] - BOX.x0) * k, (p[1] - BOX.y0) * k];
  ctx.clearRect(0, 0, w, h);
  if (video && video.readyState >= 2 && s.image_size[0]) {
    // Coordonnées en pixels de la vidéo : pixel = origine + point × échelle.
    const fx = video.videoWidth / s.image_size[0], fy = video.videoHeight / s.image_size[1];
    ctx.drawImage(video,
      (s.origin[0] + BOX.x0 * s.scale) * fx, (s.origin[1] + BOX.y0 * s.scale) * fy,
      (BOX.x1 - BOX.x0) * s.scale * fx, (BOX.y1 - BOX.y0) * s.scale * fy, 0, 0, w, h);
  }
  if (!frame) return;
  const lines = (pts, pairs, color, width) => {
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineCap = "round"; ctx.beginPath();
    for (const [a, b] of pairs) {
      const [x1, y1] = px(pts[a]), [x2, y2] = px(pts[b]);
      ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
    }
    ctx.stroke();
  };
  const dots = (pts, color, r) => {
    ctx.fillStyle = color;
    for (const p of pts) {
      const [x, y] = px(p);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
    }
  };
  const alpha = video ? 0.85 : 1;
  ctx.globalAlpha = alpha;
  if (frame.pose) {
    lines(frame.pose, BODY, video ? "#ffffff" : "#555", video ? 2 : 5);
    // Bras relié à la main : du poignet du squelette au poignet de la main.
    for (const [hand, wrist] of [[frame.left, 5], [frame.right, 6]]) {
      if (hand) lines([frame.pose[wrist], hand[0]], [[0, 1]], video ? "#ffffff" : "#555", 3);
    }
  }
  if (!video && frame.pose) {
    // Tête : un cercle autour du visage (ou du nez), pour situer les mains par rapport à elle.
    const n = frame.face ? frame.face.length : 1;
    const center = frame.face
      ? frame.face.reduce((a, p) => [a[0] + p[0] / n, a[1] + p[1] / n], [0, 0])
      : frame.pose[0];
    const [x, y] = px(center);
    ctx.strokeStyle = "#999"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(x, y, 0.33 * k, 0, 7); ctx.stroke();
  }
  if (frame.face) {
    for (const indices of Object.values(FACE)) {
      dots(indices.map((i) => frame.face[i]), "#8e24aa", 1.3);
    }
  }
  for (const [hand, color] of [[frame.left, "#1e88e5"], [frame.right, "#f4511e"]]) {
    if (!hand) continue;
    lines(hand, HAND, color, video ? 2 : 3);
    dots(hand, color, video ? 1.8 : 2.5);
  }
  ctx.globalAlpha = 1;
}

const players = [];
function card(s) {
  const el = document.createElement("article");
  el.className = "card"; el.dataset.glose = s.glose;
  const alerts = s.alerts.length
    ? "<ul class='alerts'>" + s.alerts.map((a) => "<li></li>").join("") + "</ul>" : "";
  el.innerHTML = `
    <div class="media">
      <video muted playsinline preload="none"></video>
      <figure><canvas class="overlay" width="330" height="300"></canvas>
        <figcaption>vidéo + squelette superposé</figcaption></figure>
      <figure><canvas class="alone" width="330" height="300"></canvas>
        <figcaption>squelette seul</figcaption></figure>
    </div>
    <h3></h3><p class="gloss"></p>${alerts}
    <div class="choice">
      <label><input type="radio" value="bon"> Bon</label>
      <label><input type="radio" value="à refaire"> À refaire</label>
    </div>
    <input class="comment" type="text" placeholder="Commentaire (facultatif)">`;
  // textContent : aucun texte venu des données n'est interprété comme du HTML.
  el.querySelector("h3").textContent = s.mot;
  el.querySelector(".gloss").textContent = s.glose;
  el.querySelectorAll(".alerts li").forEach((li, i) => { li.textContent = s.alerts[i]; });
  const comment = el.querySelector(".comment");
  comment.setAttribute("aria-label", "Commentaire pour " + s.mot);
  const radios = el.querySelectorAll("input[type=radio]");
  radios.forEach((r) => { r.name = "statut-" + s.glose; });
  const apply = () => {
    const choice = saved[s.glose] || {};
    radios.forEach((r) => { r.checked = r.value === choice.status; });
    comment.value = choice.comment || "";
    el.classList.toggle("bon", choice.status === "bon");
    el.classList.toggle("refaire", choice.status === "à refaire");
  };
  radios.forEach((r) => r.addEventListener("change", () => {
    saved[s.glose] = { status: r.value, comment: comment.value }; save(); apply(); filter();
  }));
  comment.addEventListener("input", () => {
    saved[s.glose] = { ...(saved[s.glose] || {}), comment: comment.value }; save();
  });
  apply();
  const video = el.querySelector("video");
  // Pas de fin dans l'adresse (#t=début,fin) : le navigateur mettrait la vidéo en pause
  // à la fin du passage et la boucle s'arrêterait. La fin est gérée dans tick().
  video.dataset.src = s.video_url + "#t=" + s.start_s;
  video.loop = true;
  players.push({ el, video, overlay: el.querySelector(".overlay"),
                 alone: el.querySelector(".alone"), sign: s, visible: false });
  return el;
}

const container = document.getElementById("cards");
SIGNS.forEach((s) => container.appendChild(card(s)));

// Une vidéo ne se charge et ne joue que si sa carte est à l'écran (200 vidéos sinon).
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    const p = players.find((x) => x.el === entry.target);
    p.visible = entry.isIntersecting;
    if (p.visible) {
      if (!p.video.src) { p.video.src = p.video.dataset.src; }
      p.video.playbackRate = Number(document.getElementById("speed").value);
      p.video.play().catch(() => {});
    } else { p.video.pause(); }
  }
}, { rootMargin: "200px" });
players.forEach((p) => observer.observe(p.el));

function tick() {
  for (const p of players) {
    if (!p.visible) continue;
    const s = p.sign, v = p.video;
    // Boucle sur le passage gardé ; le squelette suit l'horloge de la vidéo.
    if (v.currentTime >= s.end_s || v.currentTime < s.start_s - 0.05) v.currentTime = s.start_s;
    if (v.paused && v.readyState >= 2) v.play().catch(() => {});
    const elapsed = Math.floor((v.currentTime - s.start_s) * s.fps);
    const i = Math.min(s.frames.length - 1, Math.max(0, elapsed));
    draw(p.overlay, s.frames[i], s, v);
    draw(p.alone, s.frames[i], s, null);
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

document.getElementById("speed").addEventListener("change", (e) => {
  players.forEach((p) => { p.video.playbackRate = Number(e.target.value); });
});
function filter() {
  const todo = document.getElementById("todo").checked;
  for (const p of players) {
    const done = !!(saved[p.sign.glose] || {}).status;
    p.el.classList.toggle("hidden", todo && done);
  }
}
document.getElementById("todo").addEventListener("change", filter);
function updateCount() {
  const done = SIGNS.filter((s) => (saved[s.glose] || {}).status).length;
  const good = SIGNS.filter((s) => (saved[s.glose] || {}).status === "bon").length;
  document.getElementById("count").textContent =
    `${done} / ${TOTAL} vérifiés · ${good} bons · ${done - good} à refaire`;
}
updateCount();

document.getElementById("export").addEventListener("click", () => {
  const quote = (t) => /[",\\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
  const rows = ["glose,statut,commentaire"];
  for (const s of SIGNS) {
    const c = saved[s.glose];
    if (c && c.status) rows.push([s.glose, c.status, c.comment || ""].map(quote).join(","));
  }
  const blob = new Blob([rows.join("\\n") + "\\n"], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "verification.csv"; a.click();
});
</script>
</body>
</html>
"""


def vocabulary_cards(
    vocabulary: Path, clean_dir: Path, quality: dict, previous: dict[str, tuple[str, str]]
) -> dict[str, SignCard]:
    cards = {}
    for meta in metas_from_vocabulary(load_vocabulary(vocabulary)):
        path = clean_dir / f"{meta.glose}.npz"
        if not path.exists():
            continue
        sign = load_clean(path)
        status, comment = previous.get(meta.glose, ("", ""))
        cards[meta.glose] = SignCard(
            glose=meta.glose,
            mot=meta.mot,
            alerts=quality["signs"].get(meta.glose, {}).get("alerts", []),
            video_url=video_url(meta.source),
            start_s=round(sign.trim[0] / sign.fps, 3),
            end_s=round(sign.trim[1] / sign.fps, 3),
            fps=sign.fps,
            frames=to_frames(sign, PAGE_DECIMALS),
            status=status,
            comment=comment,
            origin=sign.origin,
            scale=sign.scale,
            image_size=sign.image_size,
        )
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère la page de vérification des signes.")
    parser.add_argument("--vocabulary", type=Path, default=DEFAULT_VOCABULARY)
    parser.add_argument("--clean-dir", type=Path, default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--quality", type=Path, default=DEFAULT_QUALITY_REPORT)
    parser.add_argument("--verification", type=Path, default=DEFAULT_VERIFICATION)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    quality = json.loads(args.quality.read_text(encoding="utf-8"))
    previous = read_previous(args.verification)
    cards = vocabulary_cards(args.vocabulary, args.clean_dir, quality, previous)
    ordered = [cards[g] for g in quality["review_order"] if g in cards]
    ordered += [c for g, c in cards.items() if g not in quality["review_order"]]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_sign_page(ordered), encoding="utf-8")
    flagged = sum(1 for c in ordered if c.alerts)
    print(f"{len(ordered)} signe(s), dont {flagged} avec alertes -> {args.out}")


if __name__ == "__main__":
    main()
