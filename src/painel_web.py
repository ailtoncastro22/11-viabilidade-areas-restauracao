"""Gera o mapa interativo de prospecção (outputs/painel_arr.html).

- Raster de aptidão (0–100) sobreposto ao mapa, reprojetado para WGS84
- Imóveis CAR coloridos pela aptidão média da área elegível
- Controle de "área elegível mínima": o ranking é refeito na hora, como o parâmetro
  --area-minima do script; a lista filtrada pode ser baixada em CSV para a equipe de campo

Uso:  python src/painel_web.py   (depois de src/analisar.py)
"""
import base64
import io
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from rasterio.features import rasterize
from rasterio.warp import Resampling, calculate_default_transform, reproject

from painel import gerar

RAIZ = Path(__file__).resolve().parents[1]
RAMPA = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # sequencial azul (claro = baixa aptidão)


def png_aptidao(caminho):
    """Reprojeta o raster para EPSG:4326 e pinta com a rampa sequencial. Devolve (png base64, limites)."""
    with rasterio.open(caminho) as src:
        tr, w, h = calculate_default_transform(src.crs, "EPSG:4326", src.width, src.height, *src.bounds)
        dst = np.full((h, w), np.nan, dtype="float32")
        reproject(rasterio.band(src, 1), dst, dst_transform=tr, dst_crs="EPSG:4326",
                  src_nodata=src.nodata, dst_nodata=np.nan, resampling=Resampling.nearest)
    cores = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in RAMPA])
    vmin, vmax = np.nanpercentile(dst, [2, 98])          # estica a rampa onde estão os dados
    pos = np.linspace(vmin, vmax, len(RAMPA))
    v = np.clip(np.nan_to_num(dst, nan=vmin), vmin, vmax)
    rgb = np.stack([np.interp(v, pos, cores[:, k]) for k in range(3)], axis=-1).astype("uint8")
    alfa = np.where(np.isnan(dst), 0, 215).astype("uint8")
    buf = io.BytesIO()
    Image.fromarray(np.dstack([rgb, alfa]), "RGBA").save(buf, "PNG", optimize=True)
    oeste, norte = tr * (0, 0)
    leste, sul = tr * (w, h)
    return base64.b64encode(buf.getvalue()).decode(), [[sul, oeste], [norte, leste]], [round(float(vmin)), round(float(vmax))]


def main():
    D, OUT = RAIZ / "data", RAIZ / "outputs"
    car = gpd.read_file(D / "car_imoveis.geojson")
    with rasterio.open(OUT / "aptidao.tif") as src:
        apt = src.read(1, masked=True)
        px_ha = abs(src.transform.a * src.transform.e) / 1e4
        ids = rasterize(zip(car.geometry, range(1, len(car) + 1)), out_shape=src.shape, transform=src.transform, dtype="int32")
    valido = ~apt.mask & (ids > 0)
    n = np.bincount(ids[valido], minlength=len(car) + 1)[1:]
    s = np.bincount(ids[valido], weights=apt.data[valido], minlength=len(car) + 1)[1:]
    car["area_elegivel_ha"] = (n * px_ha).round(1)
    car["aptidao_media"] = np.where(n > 0, s / np.maximum(n, 1), np.nan).round(1)
    car["pct_elegivel"] = (100 * car.area_elegivel_ha / car.area_ha).round(1)
    rk = pd.read_csv(OUT / "ranking_imoveis.csv")[["cod_imovel", "app_degradada_ha"]]
    car = car.merge(rk, on="cod_imovel", how="left")

    png, limites, faixa = png_aptidao(OUT / "aptidao.tif")
    simp = lambda g, tol: json.loads(g.assign(geometry=g.geometry.simplify(tol)).to_crs("EPSG:4326").to_json(drop_id=True, to_wgs84=False))
    dados = {
        "imoveis": simp(car[["cod_imovel", "situacao", "area_ha", "area_elegivel_ha", "aptidao_media", "pct_elegivel", "app_degradada_ha", "geometry"]], 20),
        "protegidas": simp(gpd.read_file(D / "areas_protegidas.geojson"), 40),
        "rios": simp(gpd.read_file(D / "hidrografia.geojson"), 30),
        "estradas": simp(gpd.read_file(D / "rodovias.geojson"), 30),
        "funil": pd.read_csv(OUT / "funil_elegibilidade.csv").values.tolist(),
        "png": png, "limites": limites, "rampa": RAMPA, "faixa": faixa,
    }

    css = """
.layout{display:grid;grid-template-columns:1fr minmax(320px,460px);gap:14px}
@media (max-width:980px){.layout{grid-template-columns:1fr}}
#mapa{height:640px}
.layout .tabela-wrap{max-height:470px}
.barra-cor{height:10px;border-radius:5px;width:180px;display:inline-block;vertical-align:middle;margin:0 6px}
"""
    corpo = """
<div class="filtros">
  <label>Área elegível mínima por imóvel: <b id="v-min"></b><input type="range" id="f-min" min="0" max="1500" step="50" value="300"></label>
  <label>Aptidão média mínima: <b id="v-apt"></b><input type="range" id="f-apt" min="0" max="90" step="5" value="0"></label>
  <label style="flex-direction:row;align-items:center;gap:6px"><input type="checkbox" id="f-raster" checked> raster de aptidão</label>
  <button class="botao" id="csv">Baixar lista (CSV)</button>
</div>
<section class="kpis" id="kpis"></section>
<div class="layout">
  <div class="cartao" style="min-width:0"><div id="mapa" class="mapa"></div>
    <div class="legenda"><span>Aptidão: <b id="vmin"></b><span class="barra-cor" id="barra"></span><b id="vmax"></b></span>
      <span><i style="border:2px solid var(--text)"></i>Imóvel candidato</span><span><i style="border:1px solid var(--axis)"></i>Fora do critério</span>
      <span><i style="border:2px dashed #2b6e3f"></i>UC / TI</span><span><i style="background:#2f8fd6;height:3px"></i>Rios</span></div></div>
  <div class="cartao"><h2>Ranking de imóveis</h2><p class="nota">Ordenado pela aptidão média. Clique para localizar.</p><div class="tabela-wrap" id="ranking"></div></div>
</div>
<div class="grade" style="margin-top:14px">
  <div class="cartao largo"><h2>Funil de elegibilidade</h2><p class="nota">Cada critério recorta o que sobrou do anterior</p><div class="area-grafico"><canvas id="g-funil"></canvas></div></div>
</div>"""

    script = r"""
$("#barra").style.background = `linear-gradient(90deg, ${D.rampa.join(",")})`;
$("#vmin").textContent = D.faixa[0]; $("#vmax").textContent = D.faixa[1];
const corApt = (v) => { const p = Math.max(0, Math.min(1, (v - D.faixa[0]) / (D.faixa[1] - D.faixa[0]))) * (D.rampa.length - 1), i = Math.floor(p); return D.rampa[Math.min(i + (p - i > 0.5 ? 1 : 0), D.rampa.length - 1)]; };
const mapa = mapaBase("mapa");
const raster = L.imageOverlay("data:image/png;base64," + D.png, D.limites, { opacity: 0.9 }).addTo(mapa);
L.geoJSON(D.protegidas, { style: { color: "#2b6e3f", weight: 2, dashArray: "6 5", fillOpacity: 0.05 }, onEachFeature: (f, l) => l.bindTooltip(f.properties.nome) }).addTo(mapa);
L.geoJSON(D.rios, { style: (f) => ({ color: "#2f8fd6", weight: f.properties.largura_m > 50 ? 3 : 1.5 }), onEachFeature: (f, l) => l.bindTooltip(`${f.properties.nome} (${f.properties.largura_m} m)`) }).addTo(mapa);
L.geoJSON(D.estradas, { style: { color: "#8a6d3b", weight: 1.5, dashArray: "4 3" }, interactive: false }).addTo(mapa);
let candidatos = [], selecionado = null;
const camadas = {};
const imoveis = L.geoJSON(D.imoveis, {
  style: () => ({ weight: 1 }),
  onEachFeature: (f, l) => { camadas[f.properties.cod_imovel] = l; l.bindPopup(() => ficha(f.properties)); },
}).addTo(mapa);
mapa.fitBounds(imoveis.getBounds());
$("#f-raster").addEventListener("change", (e) => (e.target.checked ? raster.addTo(mapa) : raster.remove()));

function ficha(p) {
  const r = candidatos.findIndex((c) => c.cod_imovel === p.cod_imovel);
  return `<b>${esc(p.cod_imovel)}</b><br>CAR ${esc(p.situacao)} · ${nf(p.area_ha)} ha<br>Elegível: <b>${nf(p.area_elegivel_ha)} ha</b> (${pct(p.pct_elegivel)})<br>` +
    `Aptidão média: ${p.aptidao_media == null ? "–" : nf(p.aptidao_media, 1)}` + (p.app_degradada_ha ? `<br>APP degradada (passivo): ${nf(p.app_degradada_ha)} ha` : "") +
    (r >= 0 ? `<br><b>#${r + 1} no ranking</b>` : "");
}

function atualizar() {
  const min = +$("#f-min").value, ap = +$("#f-apt").value;
  $("#v-min").textContent = nf(min) + " ha"; $("#v-apt").textContent = nf(ap);
  candidatos = D.imoveis.features.map((f) => f.properties)
    .filter((p) => p.area_elegivel_ha >= Math.max(min, 0.01) && (p.aptidao_media ?? 0) >= ap)
    .sort((a, b) => b.aptidao_media - a.aptidao_media);
  const ok = new Set(candidatos.map((c) => c.cod_imovel));
  imoveis.setStyle((f) => ok.has(f.properties.cod_imovel)
    ? { color: f.properties.cod_imovel === selecionado ? cor("--crit") : cor("--text"), weight: f.properties.cod_imovel === selecionado ? 3.5 : 1.6, fillColor: corApt(f.properties.aptidao_media), fillOpacity: $("#f-raster").checked ? 0.05 : 0.55 }
    : { color: cor("--axis"), weight: 0.7, fillOpacity: 0 });
  const top10 = candidatos.slice(0, 10);
  kpis("#kpis", [
    { rotulo: "Imóveis candidatos", valor: nf(candidatos.length), nota: `de ${D.imoveis.features.length} no CAR` },
    { rotulo: "Área elegível nos candidatos", valor: nf(soma(candidatos, (c) => c.area_elegivel_ha)) + " ha" },
    { rotulo: "Top 10 somam", valor: nf(soma(top10, (c) => c.area_elegivel_ha)) + " ha" },
    { rotulo: "Aptidão média (top 10)", valor: top10.length ? nf(soma(top10, (c) => c.aptidao_media) / top10.length, 1) : "–" },
  ]);
  tabela("#ranking", [
    { chave: "rank", rotulo: "#", num: true }, { chave: "cod", rotulo: "Imóvel (CAR)" },
    { chave: "area_elegivel_ha", rotulo: "Elegível (ha)", num: true, fmt: (v) => nf(v) },
    { chave: "aptidao_media", rotulo: "Aptidão", num: true, fmt: (v) => nf(v, 1) }],
    candidatos.map((c, i) => ({ ...c, rank: i + 1, cod: c.cod_imovel.slice(0, 20) + "…" })),
    { aoClicar: (c) => { selecionado = c.cod_imovel; atualizar(); const l = camadas[c.cod_imovel]; mapa.fitBounds(l.getBounds().pad(0.6)); l.openPopup(); },
      chaveLinha: (c) => c.cod_imovel, selecionada: selecionado });
}
$$("#f-min, #f-apt, #f-raster").forEach((e) => e.addEventListener("input", atualizar));
$("#csv").addEventListener("click", () => baixar("imoveis_candidatos.csv", "﻿" + ["ranking,cod_imovel,situacao,area_ha,area_elegivel_ha,pct_elegivel,aptidao_media"]
  .concat(candidatos.map((c, i) => [i + 1, c.cod_imovel, c.situacao, c.area_ha, c.area_elegivel_ha, c.pct_elegivel, c.aptidao_media].join(","))).join("\n"), "text/csv"));
atualizar();

grafico("g-funil", { type: "bar", data: { labels: D.funil.map((f) => f[0]), datasets: [{ data: D.funil.map((f) => f[1]), backgroundColor: D.funil.map((_, i) => (i === D.funil.length - 1 ? SERIES()[2] : SERIES()[0])) }] },
  options: { indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${nf(c.raw)} ha (${pct(D.funil[c.dataIndex][2])} da área de estudo)` } } },
    scales: { x: { ticks: { callback: (v) => compacto(v) + " ha", maxTicksLimit: 6 } }, y: { grid: { display: false } } } } });
"""
    destino = gerar(OUT / "painel_arr.html", "Prospecção de áreas para restauração (ARR)",
                    "Onde estão as áreas elegíveis e quais imóveis procurar primeiro. Ajuste os critérios mínimos: o ranking e o mapa "
                    "se atualizam, e a lista pode ser baixada para a equipe de campo.",
                    dados, corpo, script, libs=("chart", "leaflet"), repo="11-viabilidade-areas-restauracao", css_extra=css,
                    rodape="Códigos de CAR e áreas protegidas fictícios.")
    print(f"Painel salvo em {destino} ({destino.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
