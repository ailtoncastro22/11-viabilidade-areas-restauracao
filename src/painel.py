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
:root{color-scheme:light;--bg:#f6f6f4;--surface:#ffffff;--text:#191919;--text2:#666666;--line:#e3e3e0;
--grid:#ececec;--axis:#c2c2c2;--accent:#1b64be;--hover:#f1f5fb;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647;
--good:#0aac23;--warn:#fbb315;--serious:#f18a59;--crit:#dc3c3d;
--seq1:#cce3fd;--seq2:#84b9f3;--seq3:#338ced;--seq4:#1b64be;--seq5:#0e3d7e}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#111111;--surface:#191919;--text:#efefef;
--text2:#9c9c9c;--line:#2c2c2c;--grid:#262626;--axis:#474747;--accent:#6aabf1;--hover:#1f2733;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.pagina{max-width:1240px;margin:0 auto;padding:20px 16px 40px}
.topo{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:flex-start;margin-bottom:14px}
.topo h1{font-size:1.45rem;margin:0 0 2px;letter-spacing:-.01em}
.topo p{margin:0;color:var(--text2);max-width:780px}
.links{display:flex;gap:8px;flex-wrap:wrap}
.links a,.botao{font-size:.85rem;text-decoration:none;color:var(--text);border:1px solid var(--line);
background:var(--surface);padding:6px 11px;border-radius:8px;cursor:pointer;font-family:inherit}
.links a:hover,.botao:hover{border-color:var(--accent);color:var(--accent)}
.botao.primario{background:var(--accent);color:#fff;border-color:var(--accent)}
.botao.primario:hover{color:#fff;filter:brightness(1.08)}
.filtros{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:flex-end;background:var(--surface);
border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin-bottom:14px;position:sticky;top:0;z-index:500}
.filtros label{display:flex;flex-direction:column;font-size:.75rem;color:var(--text2);gap:3px}
select,input[type=text],input[type=number],input[type=search],textarea{font:inherit;color:var(--text);
background:var(--bg);border:1px solid var(--line);border-radius:7px;padding:5px 8px;min-width:130px}
input[type=range]{min-width:160px;accent-color:var(--accent)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.kpi span{display:block;font-size:.78rem;color:var(--text2)}
.kpi strong{display:block;font-size:1.5rem;font-weight:650;letter-spacing:-.01em;margin-top:2px}
.kpi small{color:var(--text2);font-size:.78rem}
.grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:14px}
.cartao{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;min-width:0}
.cartao.largo{grid-column:1/-1}
.cartao h2{font-size:1rem;margin:0 0 2px}
.cartao .nota{color:var(--text2);font-size:.8rem;margin:0 0 8px}
.area-grafico{position:relative;height:280px}
.area-grafico.alto{height:380px}
.mapa{height:520px;border-radius:10px;border:1px solid var(--line)}
.tabela-wrap{overflow:auto;max-height:420px;border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:.83rem}
th,td{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{position:sticky;top:0;background:var(--surface);color:var(--text2);font-weight:600;cursor:pointer;user-select:none}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
tbody tr:hover{background:var(--hover)}
tr.sel{background:var(--hover);outline:2px solid var(--accent);outline-offset:-2px}
.selo{display:inline-flex;align-items:center;gap:5px;font-size:.78rem;padding:1px 8px;border-radius:99px;
border:1px solid var(--line);white-space:nowrap}
.selo::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--c,var(--text2))}
.legenda{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:.8rem;color:var(--text2);margin:6px 0}
.legenda i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:5px;vertical-align:-2px}
.dica{font-size:.8rem;color:var(--text2)}
footer{margin-top:22px;color:var(--text2);font-size:.8rem}
code,pre,textarea.codigo{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.leaflet-container{background:var(--bg);font:inherit}
@media (max-width:600px){.mapa{height:380px}.kpi strong{font-size:1.25rem}}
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
  Chart.defaults.font.family = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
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
  return m;
}
// eixo em R$ compacto
const eixoBRL = { ticks: { callback: (v) => "R$ " + compacto(v), maxRotation: 0, maxTicksLimit: 6 } };
const eixoNum = { ticks: { callback: (v) => compacto(v), maxRotation: 0, maxTicksLimit: 6 } };
"""


def gerar(destino, titulo, subtitulo, dados, corpo, script, libs=("chart",), repo=None, css_extra="", rodape=""):
    json_dados = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    links = f'<a href="{PORTFOLIO}">← Portfólio</a>'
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
<header class="topo">
  <div><h1>{escape(titulo)}</h1><p>{subtitulo}</p></div>
  <nav class="links">{links}</nav>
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
