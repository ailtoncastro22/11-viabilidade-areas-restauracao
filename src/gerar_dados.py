"""Gera dados sintéticos de uma região fictícia do Pará para o estudo de viabilidade:

- data/uso_2015.tif, data/uso_2025.tif   uso e cobertura (códigos da legenda MapBiomas), 50 m
- data/mde.tif                           modelo digital de elevação (m)
- data/car_imoveis.geojson               imóveis rurais (estilo CAR/SICAR), com situação do cadastro
- data/areas_protegidas.geojson          uma Unidade de Conservação e uma Terra Indígena
- data/hidrografia.geojson (com largura do rio), data/rodovias.geojson
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import LineString, MultiPoint, Point, box
from shapely.ops import voronoi_diagram

RNG = np.random.default_rng(1111)
BASE = Path(__file__).resolve().parents[1] / "data"
UTM = "EPSG:31982"  # SIRGAS 2000 / UTM 22S
PIXEL, N = 50, 800  # 40 x 40 km
X0, Y0 = 760_000, 9_700_000  # canto superior esquerdo (~ -2,7° / -48,6°, nordeste do Pará)
FLORESTA, PASTAGEM, SOJA, URBANO, AGUA = 3, 15, 39, 24, 33  # códigos MapBiomas
TRANSFORM = from_origin(X0, Y0, PIXEL, PIXEL)
REGIAO = box(X0, Y0 - N * PIXEL, X0 + N * PIXEL, Y0)


def campo(sigma):
    z = gaussian_filter(RNG.normal(size=(N, N)), sigma)
    return (z - z.mean()) / z.std()


def linha_sinuosa(p0, p1, amplitude, n=30):
    t = np.linspace(0, 1, n)
    x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
    desvio = np.cumsum(RNG.normal(0, amplitude, n))
    desvio -= np.linspace(desvio[0], desvio[-1], n)  # começa e termina nos pontos dados
    nx, ny = -(p1[1] - p0[1]), p1[0] - p0[0]
    norma = np.hypot(nx, ny)
    return LineString(zip(x + desvio * nx / norma, y + desvio * ny / norma))


def raster(geoms, valor=1, all_touched=True):
    return rasterize([(g, valor) for g in geoms], out_shape=(N, N), transform=TRANSFORM, all_touched=all_touched, dtype="uint8")


def salvar(nome, arr, dtype):
    perfil = {"driver": "GTiff", "height": N, "width": N, "count": 1, "dtype": dtype, "crs": UTM,
              "transform": TRANSFORM, "compress": "lzw"}
    with rasterio.open(BASE / nome, "w", **perfil) as dst:
        dst.write(arr.astype(dtype), 1)


def main() -> None:
    BASE.mkdir(exist_ok=True)
    xa, ya, xb = X0, Y0 - N * PIXEL, X0 + N * PIXEL
    rodovias = gpd.GeoDataFrame({"nome": ["PA-000", "Vicinal Norte", "Vicinal Leste"]}, geometry=[
        linha_sinuosa((xa, Y0 - 26_000), (xb, Y0 - 12_000), 400),
        linha_sinuosa((X0 + 14_000, Y0 - 23_000), (X0 + 20_000, Y0), 300),
        linha_sinuosa((X0 + 27_000, Y0 - 15_000), (X0 + 36_000, ya), 300),
    ], crs=UTM)
    rios = gpd.GeoDataFrame({"nome": ["Rio Acará-Mirim", "Igarapé Grande", "Igarapé do Meio"], "largura_m": [120, 25, 8]}, geometry=[
        linha_sinuosa((xa, Y0 - 6_000), (xb, ya + 8_000), 700),
        linha_sinuosa((X0 + 8_000, ya), (X0 + 18_000, Y0 - 17_000), 500),
        linha_sinuosa((X0 + 30_000, Y0), (X0 + 25_000, Y0 - 21_000), 500),
    ], crs=UTM)

    # relevo: colinas suaves que descem até os rios
    dist_rio = distance_transform_edt(raster(rios.geometry) == 0) * PIXEL
    mde = 40 + 0.004 * dist_rio + 18 * campo(25) + 10 * campo(6)

    # uso 2015: desmatamento avança a partir das estradas
    dist_estrada = distance_transform_edt(raster(rodovias.geometry) == 0) * PIXEL
    pressao = campo(18) * 0.9 + np.exp(-dist_estrada / 6_000) * 2.6
    uso15 = np.where(pressao > 0.9, PASTAGEM, FLORESTA)
    plano = np.hypot(*np.gradient(mde, PIXEL)) * 100 < 4
    uso15[(uso15 == PASTAGEM) & plano & (campo(10) > 0.6)] = SOJA

    # 2025: novas aberturas na borda da floresta e um pouco de regeneração em pastos antigos
    borda = (distance_transform_edt(uso15 == FLORESTA) * PIXEL < 900) & (uso15 == FLORESTA)
    uso25 = uso15.copy()
    uso25[borda & (campo(5) > 0.4)] = PASTAGEM
    uso25[(uso15 == PASTAGEM) & (campo(4) > 1.6)] = FLORESTA
    cidade = Point(X0 + 15_800, Y0 - 22_500).buffer(1_400)
    for uso in (uso15, uso25):
        uso[raster(rios.buffer(rios["largura_m"] / 2).geometry, all_touched=False) == 1] = AGUA
        uso[raster([cidade]) == 1] = URBANO

    # imóveis CAR (Voronoi), áreas protegidas
    pts = MultiPoint([(RNG.uniform(xa, xb), RNG.uniform(ya, Y0)) for _ in range(85)])
    lotes = [c.intersection(REGIAO) for c in voronoi_diagram(pts, envelope=REGIAO).geoms]
    car = gpd.GeoDataFrame({
        "cod_imovel": [f"PA-1500000-{RNG.integers(0, 16**8):08X}{RNG.integers(0, 16**8):08X}" for _ in lotes],
        "situacao": RNG.choice(["Ativo", "Pendente", "Cancelado"], len(lotes), p=[0.82, 0.12, 0.06]),
    }, geometry=lotes, crs=UTM)
    car["area_ha"] = (car.area / 1e4).round(1)
    protegidas = gpd.GeoDataFrame({"nome": ["Reserva Biológica do Tracuá", "Terra Indígena Arapiri"],
                                   "tipo": ["UC Proteção Integral", "Terra Indígena"]}, geometry=[
        Point(X0 + 33_000, Y0 - 6_000).buffer(5_500).intersection(REGIAO),
        Point(X0 + 3_000, ya + 6_000).buffer(7_000).intersection(REGIAO)], crs=UTM)
    car = car[~car.intersects(protegidas.union_all().buffer(-500))].reset_index(drop=True)  # não há CAR dentro de UC/TI

    salvar("uso_2015.tif", uso15, "uint8")
    salvar("uso_2025.tif", uso25, "uint8")
    salvar("mde.tif", mde, "float32")
    car.to_file(BASE / "car_imoveis.geojson")
    protegidas.to_file(BASE / "areas_protegidas.geojson")
    rios.to_file(BASE / "hidrografia.geojson")
    rodovias.to_file(BASE / "rodovias.geojson")
    print(f"Rasters {N}x{N} ({PIXEL} m); {len(car)} imóveis CAR; floresta 2015 {np.mean(uso15 == FLORESTA):.0%}, 2025 {np.mean(uso25 == FLORESTA):.0%}")


if __name__ == "__main__":
    main()
