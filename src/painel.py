"""Monta um painel HTML interativo e autocontido (abre direto no navegador, sem servidor).

Uso: gerar(destino, titulo, subtitulo, dados, corpo_html, script_js, libs=("chart",), repo="...")

- `dados` (dict) vai embutido como JSON e fica disponível no JS como `D`
- `libs`: "chart" (Chart.js), "leaflet" (mapas), "sql" (SQLite no navegador, sql.js), "xlsx" (ler planilhas)
- O kit já traz: tema claro/escuro, paleta acessível, formatação pt-BR, KPIs, tabelas e
  um helper `grafico(id, config)` que recria o gráfico quando os filtros mudam.
"""
import json
from html import escape
from pathlib import Path

LIBS = {
    "chart": '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>',
    "leaflet": '<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">\n'
               '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>',
    "sql": '<script src="https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.10.3/sql-wasm.js"></script>',
    "xlsx": '<script src="https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"></script>',
}
PORTFOLIO = "https://ailtoncastro22.github.io"

CSS = """
/* Identidade "Atlas de Campo" (a mesma do site). As fontes vêm de ../fonts quando a demo é servida pelo
   site; aberta direto do repositório, cai nas fontes do sistema sem quebrar nada. */
@font-face{font-family:"Fraunces";src:url(../fonts/fraunces-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:"Hanken Grotesk";src:url(../fonts/hanken-grotesk-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:"JetBrains Mono";src:url(../fonts/jetbrains-mono-latin-wght-normal.woff2) format("woff2");font-weight:100 800;font-display:swap}
:root{color-scheme:light;--bg:#F2EFE6;--surface:#FAF8F2;--text:#15241C;--text2:#4B5A50;--line:#D3CCB9;--line2:#7C7661;
--grid:#E4DFD1;--axis:#B7B09B;--accent:#1F5E3F;--on-accent:#fff;--hover:#EBE7DA;--alert:#8E4420;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647;
--good:#0aac23;--warn:#fbb315;--serious:#f18a59;--crit:#dc3c3d;
--seq1:#cce3fd;--seq2:#84b9f3;--seq3:#338ced;--seq4:#1b64be;--seq5:#0e3d7e;
--f-display:"Fraunces",Georgia,"Times New Roman",serif;--f-text:"Hanken Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
--f-mono:"JetBrains Mono",ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#0E1612;--surface:#14201A;--text:#E6EAE1;--text2:#A1B1A5;
--line:#2A3D33;--line2:#6A8576;--grid:#22332A;--axis:#3E5447;--accent:#7CC79A;--on-accent:#0E1612;--hover:#1B2A22;--alert:#E39B6E;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 var(--f-text);-webkit-font-smoothing:antialiased}
.pagina{max-width:1240px;margin:0 auto;padding:18px 16px 40px}
.marca-topo{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-bottom:14px;margin-bottom:18px;border-bottom:1px solid var(--line)}
.marca{display:inline-flex;align-items:center;gap:.55rem;color:var(--text);text-decoration:none;font-weight:600}
.marca svg{width:20px;height:20px}
.marca .m-sel{fill:none;stroke:var(--alert);stroke-width:1.5}
.marca .m-iso{fill:none;stroke:var(--accent);stroke-width:1.2}
.topo{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:flex-end;margin-bottom:16px}
.eyebrow{display:flex;align-items:center;gap:.55rem;margin:0 0 6px;font:500 .72rem/1.4 var(--f-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--text2)}
.eyebrow i{width:10px;height:10px;border:1.5px solid var(--alert);display:inline-block}
.topo h1{font:500 clamp(1.6rem,1.2rem + 1.6vw,2.4rem)/1.1 var(--f-display);margin:0 0 6px;letter-spacing:-.015em}
.topo p{margin:0;color:var(--text2);max-width:760px}
.links{display:flex;gap:8px;flex-wrap:wrap}
.links a,.botao{font:500 .85rem var(--f-text);text-decoration:none;color:var(--text);border:1px solid var(--line2);
background:transparent;padding:8px 12px;border-radius:4px;cursor:pointer;min-height:40px;display:inline-flex;align-items:center}
.links a:hover,.botao:hover{border-color:var(--text)}
.botao.primario{background:var(--accent);color:var(--on-accent);border-color:var(--accent)}
.botao.primario:hover{filter:brightness(1.08)}
.filtros{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:flex-end;background:color-mix(in oklab,var(--bg) 88%,transparent);
-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin-bottom:14px;position:sticky;top:0;z-index:500}
.filtros label{display:flex;flex-direction:column;font:500 .7rem var(--f-mono);letter-spacing:.06em;text-transform:uppercase;color:var(--text2);gap:4px}
select,input[type=text],input[type=number],input[type=search],textarea{font:400 .9rem var(--f-text);color:var(--text);
background:var(--surface);border:1px solid var(--line2);border-radius:4px;padding:6px 8px;min-width:130px;text-transform:none;letter-spacing:0}
input[type=range]{min-width:160px;accent-color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0;margin-bottom:16px;border-block:1px solid var(--line)}
.kpi{padding:12px 16px;border-inline-start:1px solid var(--line)}
.kpi:first-child{border-inline-start:0;padding-inline-start:0}
.kpi span{display:block;font:500 .7rem/1.4 var(--f-mono);letter-spacing:.07em;text-transform:uppercase;color:var(--text2)}
.kpi strong{display:block;font:340 clamp(1.6rem,1.2rem + 1.2vw,2.2rem)/1.15 var(--f-display);font-variant-numeric:tabular-nums lining-nums;letter-spacing:-.015em;margin-top:4px}
.kpi small{color:var(--text2);font:500 .75rem var(--f-mono)}
.grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:14px}
.cartao{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px;min-width:0}
.cartao.largo{grid-column:1/-1}
.cartao h2{font:500 1.15rem/1.25 var(--f-display);margin:0 0 4px}
.cartao .nota{color:var(--text2);font-size:.82rem;margin:0 0 10px}
.area-grafico{position:relative;height:280px}
.area-grafico.alto{height:380px}
.mapa{height:520px;border-radius:10px;border:1px solid var(--line)}
.tabela-wrap{overflow:auto;max-height:420px;border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:.84rem}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{position:sticky;top:0;background:var(--surface);color:var(--text2);font:500 .7rem var(--f-mono);letter-spacing:.06em;text-transform:uppercase;cursor:pointer;user-select:none}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
tbody tr:hover{background:var(--hover)}
tr.sel{background:var(--hover);outline:2px solid var(--accent);outline-offset:-2px}
.selo{display:inline-flex;align-items:center;gap:5px;font-size:.78rem;padding:1px 8px;border-radius:99px;
border:1px solid var(--line2);white-space:nowrap}
.selo::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--c,var(--text2))}
.legenda{display:flex;flex-wrap:wrap;gap:6px 14px;font:500 .74rem var(--f-mono);color:var(--text2);margin:8px 0}
.legenda i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:5px;vertical-align:-2px}
.dica{font-size:.82rem;color:var(--text2)}
footer{margin-top:26px;padding-top:14px;border-top:1px solid var(--line);color:var(--text2);font:500 .74rem var(--f-mono)}
code,pre,textarea.codigo{font-family:var(--f-mono)}
.leaflet-container{background:var(--bg);font:inherit}
.norte-mapa{width:30px;height:44px;filter:drop-shadow(0 1px 1px rgba(0,0,0,.35))}
.norte-mapa .na{fill:#15241C}.norte-mapa .nb{fill:#fff;stroke:#15241C;stroke-width:1}
.norte-mapa text{font:600 12px var(--f-mono);fill:#15241C;paint-order:stroke;stroke:#fff;stroke-width:3px}
@media (max-width:600px){.mapa{height:380px}.kpi{border-inline-start:0;padding-inline:0}}
"""

JS_KIT = r"""
const D = JSON.parse(document.getElementById("dados").textContent);
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const cor = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const SERIES = () => [1, 2, 3, 4, 5, 6, 7, 8].map((i) => cor("--s" + i));
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ESC[c]);
const nf = (v, d = 0) => (v == null || isNaN(v) ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const brl = (v, d = 0) => Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL", minimumFractionDigits: d, maximumFractionDigits: d });
const compacto = (v) => new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 }).format(v);
const pct = (v, d = 1) => nf(v, d) + "%";
const soma = (a, f = (x) => x) => a.reduce((s, x) => s + (f(x) || 0), 0);
function agrupar(linhas, chave, valor) {
  const m = new Map();
  for (const l of linhas) { const k = chave(l); m.set(k, (m.get(k) || 0) + valor(l)); }
  return m;
}
function opcoes(sel, valores, todos = "Todos") {
  const el = typeof sel === "string" ? $(sel) : sel;
  el.innerHTML = (todos ? `<option value="">${esc(todos)}</option>` : "") + valores.map((v) => `<option>${esc(v)}</option>`).join("");
}
function kpis(sel, itens) {
  $(sel).innerHTML = itens.map((k) => `<div class="kpi"><span>${esc(k.rotulo)}</span><strong>${esc(k.valor)}</strong>${k.nota ? `<small>${esc(k.nota)}</small>` : ""}</div>`).join("");
}
// tabela(sel, colunas[{chave, rotulo, num, fmt, html}], linhas, {aoClicar, chaveLinha, selecionada, limite})
function tabela(sel, cols, linhas, op = {}) {
  const el = $(sel);
  el._estado = el._estado || { ordem: op.ordem || null, desc: true };
  const st = el._estado;
  let ls = [...linhas];
  if (st.ordem) {
    const c = cols.find((c) => c.chave === st.ordem);
    ls.sort((a, b) => { const x = a[st.ordem], y = b[st.ordem]; const r = c && c.num ? (x - y) : String(x).localeCompare(String(y), "pt-BR"); return st.desc ? -r : r; });
  }
  const lim = op.limite || 500;
  const cab = cols.map((c) => `<th class="${c.num ? "num" : ""}" data-c="${esc(c.chave)}">${esc(c.rotulo)}${st.ordem === c.chave ? (st.desc ? " ↓" : " ↑") : ""}</th>`).join("");
  const corpo = ls.slice(0, lim).map((l, i) => `<tr data-i="${i}" class="${op.selecionada && op.chaveLinha && op.chaveLinha(l) === op.selecionada ? "sel" : ""}" ${op.aoClicar ? 'style="cursor:pointer"' : ""}>` +
    cols.map((c) => `<td class="${c.num ? "num" : ""}">${c.html ? c.html(l) : esc(c.fmt ? c.fmt(l[c.chave], l) : l[c.chave])}</td>`).join("") + "</tr>").join("");
  el.innerHTML = `<table><thead><tr>${cab}</tr></thead><tbody>${corpo}</tbody></table>` +
    (ls.length > lim ? `<p class="dica" style="padding:6px 10px">Mostrando ${lim} de ${nf(ls.length)} linhas.</p>` : "");
  $$("th", el).forEach((th) => th.addEventListener("click", () => {
    st.desc = st.ordem === th.dataset.c ? !st.desc : true; st.ordem = th.dataset.c; tabela(sel, cols, linhas, op);
  }));
  if (op.aoClicar) $$("tbody tr", el).forEach((tr) => tr.addEventListener("click", () => op.aoClicar(ls[+tr.dataset.i])));
}
const selo = (texto, varCor) => `<span class="selo" style="--c:var(${varCor})">${esc(texto)}</span>`;
function baixar(nome, conteudo, tipo = "application/json") {
  const url = URL.createObjectURL(new Blob([conteudo], { type: tipo }));
  const a = Object.assign(document.createElement("a"), { href: url, download: nome });
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const GRAFICOS = {};
function grafico(id, cfg) {
  if (!window.Chart) return;
  GRAFICOS[id]?.destroy();
  GRAFICOS[id] = new Chart(document.getElementById(id), cfg);
  return GRAFICOS[id];
}
if (window.Chart) {
  Chart.defaults.font.family = '"Hanken Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
  Chart.defaults.color = cor("--text2");
  Chart.defaults.borderColor = cor("--grid");
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.animation.duration = 300;
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
  Chart.defaults.plugins.legend.labels.boxHeight = 12;
  Chart.defaults.plugins.legend.align = "start";
  Chart.defaults.plugins.tooltip.backgroundColor = cor("--surface");
  Chart.defaults.plugins.tooltip.titleColor = cor("--text");
  Chart.defaults.plugins.tooltip.bodyColor = cor("--text");
  Chart.defaults.plugins.tooltip.borderColor = cor("--line");
  Chart.defaults.plugins.tooltip.borderWidth = 1;
  Chart.defaults.elements.bar.borderRadius = 4;
  Chart.defaults.elements.line.borderWidth = 2;
  Chart.defaults.elements.point.radius = 0;
  Chart.defaults.elements.point.hoverRadius = 5;
  Chart.defaults.interaction = { mode: "index", intersect: false };
  Chart.defaults.scale.grid.color = cor("--grid");
  Chart.defaults.scale.border = { color: cor("--axis") };
}
// mapa base (Leaflet) com fundo cinza-claro da Esri (não exige chave de API) e escala
function mapaBase(id, opcoes = {}) {
  const m = L.map(id, { zoomSnap: 0.25, ...opcoes });
  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    attribution: "Fundo: Esri, HERE, Garmin, &copy; OpenStreetMap", maxZoom: 16 }).addTo(m);
  L.control.scale({ imperial: false }).addTo(m);
  // seta de norte: o mesmo desenho do site (metade cheia, metade vazada)
  const Norte = L.Control.extend({ options: { position: "topright" }, onAdd() {
    const d = L.DomUtil.create("div");
    d.innerHTML = '<svg class="norte-mapa" viewBox="-12 -4 24 40" aria-label="Norte" role="img"><path class="na" d="M0 0l7 19-7-5z"/><path class="nb" d="M0 0l-7 19 7-5z"/><text x="0" y="33" text-anchor="middle">N</text></svg>';
    return d; } });
  new Norte().addTo(m);
  return m;
}
// eixo em R$ compacto
const eixoBRL = { ticks: { callback: (v) => "R$ " + compacto(v), maxRotation: 0, maxTicksLimit: 6 } };
const eixoNum = { ticks: { callback: (v) => compacto(v), maxRotation: 0, maxTicksLimit: 6 } };
"""


def gerar(destino, titulo, subtitulo, dados, corpo, script, libs=("chart",), repo=None, css_extra="", rodape=""):
    json_dados = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    links = f'<a href="{PORTFOLIO}/#projetos">Todos os projetos</a>'
    prancha = f"Prancha {repo[:2]} · " if repo and repo[:2].isdigit() else ""
    if repo:
        links += f'<a href="https://github.com/ailtoncastro22/{repo}" target="_blank" rel="noopener">Código no GitHub</a>'
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titulo)}</title>
{chr(10).join(LIBS[l] for l in libs)}
<style>{CSS}{css_extra}</style>
</head>
<body>
<div class="pagina">
<div class="marca-topo">
  <a class="marca" href="{PORTFOLIO}"><svg viewBox="0 0 20 20" aria-hidden="true"><rect class="m-sel" x="2" y="2" width="16" height="16" rx="1"/><path class="m-iso" d="M4 13c3-2 5 1 8-1s3-4 4-4M4 9c2-1 4 0 6-1"/></svg>Ailton Castro</a>
  <nav class="links">{links}</nav>
</div>
<header class="topo">
  <div><p class="eyebrow"><i aria-hidden="true"></i>{prancha}Demo interativa</p><h1>{escape(titulo)}</h1><p>{subtitulo}</p></div>
</header>
{corpo}
<footer>Dados sintéticos, gerados por script com semente fixa. {rodape}</footer>
</div>
<script id="dados" type="application/json">{json_dados}</script>
<script>{JS_KIT}
{script}
</script>
</body>
</html>
"""
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    Path(destino).write_text(html, encoding="utf-8")
    return destino
