"""Estudo de viabilidade de áreas para restauração florestal / projetos de carbono ARR.

1. Filtros de elegibilidade, em sequência (funil de área)
2. Índice de aptidão (0–100) por análise multicritério nos pixels elegíveis
3. Estatística zonal por imóvel CAR e ranking dos imóveis prioritários

Uso:  python src/analisar.py [--area-minima 300]
"""
import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt, label

import cartografia as carto
import estilo

RAIZ = Path(__file__).resolve().parents[1]
DATA, OUT = RAIZ / "data", RAIZ / "outputs"
FLORESTA, PASTAGEM, SOJA, URBANO, AGUA = 3, 15, 39, 24, 33
MANCHA_MIN_HA = 50       # fragmentos elegíveis menores que isso não compensam a operação
PESOS = {"proximidade_floresta": 0.30, "acesso": 0.25, "relevo": 0.25, "custo_oportunidade": 0.20}
NOMES_USO = {FLORESTA: ("Floresta", "#1b5e20"), PASTAGEM: ("Pastagem", "#f3d36b"), SOJA: ("Agricultura (soja)", "#d98c3a"),
             URBANO: ("Área urbana", "#9e9e9e"), AGUA: ("Água", "#4f8fd6")}


def ler(nome):
    with rasterio.open(DATA / nome) as src:
        return src.read(1), src.profile


def largura_app(largura_rio_m):
    """Faixa de APP de curso d'água pela largura do rio (Lei 12.651/2012, art. 4º)."""
    for limite, app in [(10, 30), (50, 50), (200, 100), (600, 200)]:
        if largura_rio_m < limite:
            return app
    return 500


def remover_manchas_pequenas(mascara, min_pixels, zonas):
    """Mantém só manchas contínuas grandes, contadas dentro de cada imóvel (zonas = id do imóvel)."""
    saida = np.zeros_like(mascara)
    for z in np.unique(zonas[mascara]):
        rotulos, _ = label(mascara & (zonas == z), structure=np.ones((3, 3)))
        tamanhos = np.bincount(rotulos.ravel())
        saida |= (rotulos > 0) & (tamanhos[rotulos] >= min_pixels)
    return saida


def escala(arr, melhor, pior):
    """Normaliza para 0–1 (1 = melhor), saturando nos limites."""
    return np.clip((arr - pior) / (melhor - pior), 0, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--area-minima", type=float, default=300, help="ha elegíveis mínimos por imóvel (padrão 300)")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)

    uso15, perfil = ler("uso_2015.tif")
    uso25, _ = ler("uso_2025.tif")
    mde, _ = ler("mde.tif")
    t, forma = perfil["transform"], uso25.shape
    pixel_ha = t.a * -t.e / 1e4

    car = gpd.read_file(DATA / "car_imoveis.geojson").to_crs(perfil["crs"])
    protegidas = gpd.read_file(DATA / "areas_protegidas.geojson").to_crs(perfil["crs"])
    rios = gpd.read_file(DATA / "hidrografia.geojson").to_crs(perfil["crs"])
    rodovias = gpd.read_file(DATA / "rodovias.geojson").to_crs(perfil["crs"])

    def queimar(geoms, valores=None, fill=0, dtype="uint8", all_touched=False):
        valores = valores if valores is not None else [1] * len(geoms)
        return rasterize(zip(geoms, valores), out_shape=forma, transform=t, fill=fill, dtype=dtype, all_touched=all_touched)

    declividade = np.hypot(*np.gradient(mde, t.a)) * 100
    em_protegida = queimar(protegidas.geometry) == 1
    faixa_app = rios["largura_m"] / 2 + rios["largura_m"].map(largura_app)  # APP conta a partir da margem
    em_app = queimar(rios.buffer(faixa_app).geometry, all_touched=True) == 1
    car_id = queimar(car.geometry, car.index + 1, fill=0, dtype="int32")  # 0 = fora de imóvel
    car_ativo = np.isin(car_id, car.index[car["situacao"] == "Ativo"] + 1)

    # ------------------------------------------------------------ 1. funil
    filtros = [
        ("Sem floresta em 2015 e 2025 (≥ 10 anos)", (uso15 != FLORESTA) & (uso25 != FLORESTA)),
        ("Uso agropecuário (exclui água e área urbana)", np.isin(uso25, [PASTAGEM, SOJA])),
        ("Fora de UC e Terra Indígena", ~em_protegida),
        ("Fora de APP de rio (restauração já obrigatória)", ~em_app),
        ("Em imóvel com CAR ativo", car_ativo),
        (f"Manchas contínuas ≥ {MANCHA_MIN_HA} ha no imóvel", None),
    ]
    elegivel = np.ones(forma, bool)
    funil = [("Área de estudo", elegivel.sum() * pixel_ha)]
    for nome, condicao in filtros:
        elegivel = remover_manchas_pequenas(elegivel, MANCHA_MIN_HA / pixel_ha, car_id) if condicao is None else elegivel & condicao
        funil.append((nome, elegivel.sum() * pixel_ha))
    funil = pd.DataFrame(funil, columns=["etapa", "area_ha"])
    funil["pct_area_estudo"] = 100 * funil["area_ha"] / funil["area_ha"].iloc[0]
    desmatado_recente = (uso15 == FLORESTA) & (uso25 != FLORESTA)
    app_degradada = em_app & np.isin(uso25, [PASTAGEM, SOJA])

    # ----------------------------------------------------- 2. multicritério
    dist_floresta = distance_transform_edt(uso25 != FLORESTA) * t.a
    dist_estrada = distance_transform_edt(queimar(rodovias.geometry, all_touched=True) == 0) * t.a
    criterios = {
        "proximidade_floresta": escala(dist_floresta, 0, 3_000),  # perto da floresta: conectividade e regeneração
        "acesso": escala(dist_estrada, 500, 12_000),               # perto da estrada: mudas, equipe, custo
        "relevo": escala(declividade, 2, 12),                       # plano: mecanização e menos erosão
        "custo_oportunidade": np.where(uso25 == PASTAGEM, 1.0, 0.2),  # pasto custa menos que lavoura
    }
    aptidao = 100 * sum(PESOS[k] * v for k, v in criterios.items())
    aptidao = np.where(elegivel, aptidao, np.nan)
    perfil_out = perfil | {"dtype": "float32", "nodata": -9999}
    with rasterio.open(OUT / "aptidao.tif", "w", **perfil_out) as dst:
        dst.write(np.nan_to_num(aptidao, nan=-9999).astype("float32"), 1)

    # ------------------------------------------------ 3. ranking de imóveis
    ids = car_id.ravel()
    n_eleg = np.bincount(ids, weights=elegivel.ravel(), minlength=len(car) + 1)[1:]
    soma_apt = np.bincount(ids, weights=np.nan_to_num(aptidao).ravel(), minlength=len(car) + 1)[1:]
    car["area_elegivel_ha"] = n_eleg * pixel_ha
    car["pct_elegivel"] = 100 * car["area_elegivel_ha"] / car["area_ha"]
    car["aptidao_media"] = np.divide(soma_apt, n_eleg, out=np.zeros_like(soma_apt), where=n_eleg > 0)
    car["app_degradada_ha"] = np.bincount(ids, weights=app_degradada.ravel(), minlength=len(car) + 1)[1:] * pixel_ha
    candidatos = car[car["area_elegivel_ha"] >= args.area_minima].sort_values("aptidao_media", ascending=False).copy()
    candidatos["ranking"] = range(1, len(candidatos) + 1)
    top = candidatos.head(10)
    colunas = ["ranking", "cod_imovel", "situacao", "area_ha", "area_elegivel_ha", "pct_elegivel", "aptidao_media", "app_degradada_ha"]
    candidatos[colunas].round(1).to_csv(OUT / "ranking_imoveis.csv", index=False)
    top[colunas + ["geometry"]].to_crs("EPSG:4326").to_file(OUT / "imoveis_prioritarios.geojson")
    top.assign(Name="#" + top["ranking"].astype(str) + " " + top["cod_imovel"],
               Description=top["area_elegivel_ha"].round(0).astype(int).astype(str) + " ha elegíveis")[["Name", "Description", "geometry"]] \
        .to_crs("EPSG:4326").to_file(OUT / "imoveis_prioritarios.kml", driver="KML")
    funil.round(1).to_csv(OUT / "funil_elegibilidade.csv", index=False)

    # ------------------------------------------------------------ figuras
    ext = [t.c, t.c + t.a * forma[1], t.f + t.e * forma[0], t.f]
    fig, axs = plt.subplots(1, 3, figsize=(18, 7), layout="constrained")
    codigos = list(NOMES_USO)
    idx = np.searchsorted(sorted(codigos), uso25)
    axs[0].imshow(idx, extent=ext, cmap=ListedColormap([NOMES_USO[c][1] for c in sorted(codigos)]), interpolation="nearest")
    axs[0].set_title("Uso e cobertura 2025", loc="left")
    leg0 = [Patch(color=NOMES_USO[c][1], label=NOMES_USO[c][0]) for c in codigos]

    estado = np.full(forma, 0)
    estado[desmatado_recente] = 1
    estado[app_degradada] = 2
    estado[elegivel] = 3
    axs[1].imshow(estado, extent=ext, cmap=ListedColormap(["#f2f2f2", "#c0392b", "#8e44ad", "#2e7d32"]), interpolation="nearest")
    axs[1].set_title("Elegibilidade", loc="left")
    leg1 = [Patch(color="#2e7d32", label="Elegível"), Patch(color="#c0392b", label="Desmatado após 2015 (inelegível)"),
            Patch(color="#8e44ad", label="APP degradada (passivo legal)"), Patch(color="#f2f2f2", label="Demais áreas")]

    axs[2].imshow(np.full(forma, 1), extent=ext, cmap=ListedColormap(["#f2f2f2"]))
    im = axs[2].imshow(aptidao, extent=ext, cmap="RdYlGn", vmin=20, vmax=90, interpolation="nearest")
    top.boundary.plot(ax=axs[2], color="black", linewidth=1.3)
    for _, r in top.iterrows():
        p = r.geometry.representative_point()
        axs[2].text(p.x, p.y, str(r["ranking"]), fontsize=9, fontweight="bold", ha="center", va="center",
                    bbox={"boxstyle": "circle,pad=0.25", "fc": "white", "ec": "black", "lw": 0.8})
    axs[2].set_title("Aptidão (0–100) e 10 imóveis prioritários", loc="left")
    fig.colorbar(im, ax=axs[2], orientation="horizontal", location="bottom", shrink=0.7, pad=0.02, label="Índice de aptidão (só áreas elegíveis)")

    for ax, leg in zip(axs, [leg0, leg1, None]):
        protegidas.boundary.plot(ax=ax, color="#0d47a1", linewidth=1.2, linestyle="--")
        rodovias.plot(ax=ax, color="#333", linewidth=1)
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
        ax.set_xticks([])
        ax.set_yticks([])
        for lado in ax.spines.values():
            lado.set_visible(True)
            lado.set_color(carto.TINTA)
        carto.barra_escala(ax)
        if leg:
            ax.legend(handles=leg + [Patch(facecolor="none", edgecolor="#0d47a1", linestyle="--", label="UC / Terra Indígena")],
                      loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, fontsize=8, frameon=False)
    fig.canvas.draw()
    fig.set_layout_engine("none")  # congela o layout antes de pôr a rosa dos ventos
    for ax in axs:
        carto.norte(fig, ax, 0.085)
    fig.savefig(OUT / "mapa_viabilidade.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    estilo.aplicar()
    fig, ax = plt.subplots(figsize=(10, 4.8))
    y = np.arange(len(funil))[::-1]
    ax.barh(y, funil["area_ha"], color=["#B9B9AE"] + ["#A9C98A"] * (len(funil) - 2) + [estilo.VERDE], height=0.7)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    for yi, (_, r) in zip(y, funil.iterrows()):
        ax.text(r["area_ha"] + 800, yi, f"{estilo.numero(r['area_ha'])} ha ({r['pct_area_estudo']:.0f}%)", va="center", fontsize=9,
                color=estilo.TINTA)
    ax.set_yticks(y, funil["etapa"])
    ax.set_xlim(0, funil["area_ha"].max() * 1.25)
    ax.set_title("Funil de elegibilidade: quanto da área sobra a cada critério", loc="left")
    ax.set_xlabel("hectares")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}".replace(",", "."))
    fig.tight_layout()
    fig.savefig(OUT / "funil_elegibilidade.png", dpi=130)
    plt.close(fig)

    print(funil.round(1).to_string(index=False))
    print(f"\nDesmatado entre 2015 e 2025 (inelegível): {desmatado_recente.sum() * pixel_ha:,.0f} ha")
    print(f"APP de rio degradada (passivo, fora do cálculo de carbono): {app_degradada.sum() * pixel_ha:,.0f} ha")
    print(f"Imóveis com ≥ {args.area_minima:.0f} ha elegíveis: {len(candidatos)} de {len(car)}; top 10 somam "
          f"{top['area_elegivel_ha'].sum():,.0f} ha\n")
    print(top[colunas].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
