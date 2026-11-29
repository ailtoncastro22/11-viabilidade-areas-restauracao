# 🌱 Suitability of Areas for Forest Restoration (ARR)

[🇧🇷 Português](README.md) · 🇺🇸 English

A geospatial study that answers the first question of every reforestation or ARR (*Afforestation, Reforestation and Revegetation*) carbon project: **where are the eligible areas, and which rural properties should be approached first?** It combines land use on two dates, protected areas, riparian protection zones (APP), the Rural Environmental Registry (CAR) and a multi-criteria analysis, all in raster and vector with Python.

![Suitability map](outputs/mapa_viabilidade.png)

## 🖥️ Interactive demo
**[Open the demo →](https://ailtoncastro22.github.io/demos/arr.html?lang=en)** (in English, with a PT/EN switch): map with the suitability raster and the CAR properties; adjust the minimum area and the ranking is rebuilt on the spot, with a downloadable list.

To build it locally: `python src/painel_web.py` creates [`outputs/painel_arr.html`](outputs/painel_arr.html), a self-contained HTML file that opens straight in the browser.

## 🎯 Challenge
In a 160,000 ha region, not every open area can host a restoration project that generates credits:
- **recently deforested** areas cannot be eligible, otherwise the project would reward whoever cleared them;
- **Protected Areas and Indigenous Lands** are excluded;
- **degraded riparian zones (APP)** already must be restored by law (Brazilian Forest Code), which undermines **additionality**;
- the project needs to negotiate with **properties with an active CAR** and enough contiguous area.

After the filters, the remaining areas still have to be ranked by cost, logistics and chance of success.

## ⚙️ Method
**1. Eligibility funnel.** Each criterion cuts down what is left from the previous one:

| # | Criterion | How |
|---|---|---|
| 1 | No forest in 2015 **and** 2025 (≥ 10 years) | comparison of two land-use maps (MapBiomas legend) |
| 2 | Agricultural use (pasture or cropland) | excludes water and urban areas |
| 3 | Outside Protected Areas and Indigenous Lands | rasterized polygons |
| 4 | Outside river APP | strip width by river width (30/50/100 m, Law 12,651/2012, art. 4) |
| 5 | In a property with an **active** CAR | CAR rasterized with the property id |
| 6 | Contiguous patches ≥ 50 ha **within the property** | connected-component labeling (`scipy.ndimage.label`) |

**2. Suitability index (0–100)**, computed only on eligible pixels:

| Criterion | Weight | Logic |
|---|---|---|
| Distance to forest | 30% | near the forest there are more seeds, natural regeneration and connectivity |
| Access (distance to roads) | 25% | lower cost of seedlings, crews and maintenance |
| Terrain (slope from the DEM) | 25% | flat areas: mechanization and less erosion |
| Opportunity cost | 20% | pasture is cheaper to lease than cropland |

Distances are computed with the Euclidean distance transform (`distance_transform_edt`) and slope with the DEM gradient.

**3. Property ranking.** Zonal statistics per CAR property (eligible area, % of the property, mean suitability and degraded APP), done with `np.bincount` over the id raster, without looping over polygons.

## 🔍 Results
![Funnel](outputs/funil_elegibilidade.png)

- Out of **160,000 ha**, **60,800 ha remain eligible (38%)**. The biggest cut is the 10-year no-forest requirement.
- **12,500 ha were deforested between 2015 and 2025** and are **ineligible**, even though they are pasture today.
- **1,400 ha of degraded river APP** were set aside as an **environmental liability**. They can be restored, but do not count toward credits.
- **48 properties** have ≥ 300 eligible ha. The **10 priority properties add up to 15,100 ha** and were exported to **KML and GeoJSON** for the prospecting team.

| # | Property (CAR) | Area (ha) | Eligible (ha) | % eligible | Suitability |
|---|---|---|---|---|---|
| 1 | PA-1500000-13477B51F52B4322 | 1,199 | 1,094 | 91% | 88.9 |
| 2 | PA-1500000-94384A733713DBED | 1,063 | 461 | 43% | 88.1 |
| 3 | PA-1500000-57B62D116546AF4B | 2,496 | 2,285 | 92% | 87.4 |

Full ranking in [`outputs/ranking_imoveis.csv`](outputs/ranking_imoveis.csv). The suitability raster is in `outputs/aptidao.tif`.

## 📐 Reference methodologies
The funnel filters translate typical **ARR** eligibility criteria into the map:
- **Verra (VCS):** [VM0047 v1.1 — Afforestation, Reforestation and Revegetation](https://verra.org/methodologies/vm0047). The area cannot have been converted from forest in the 10 years before the project start (hence the 2015 × 2025 comparison), and the activity must be **additional**, which excludes APP already required by law.
- **[Cercarbono](https://www.cercarbono.com/):** the **ARR (CM-LU-002)** methodology has equivalent requirements for land-use eligibility, baseline and additionality.

> This repository is a **teaching simplification** with synthetic data: it shows the geospatial logic behind these steps, but does not replace the full application of the methodologies, the official tools or third-party validation/verification.

## 🗂️ Data
| File | Content |
|---|---|
| `data/uso_2015.tif`, `data/uso_2025.tif` | Land use and cover, 50 m, MapBiomas codes (3 forest, 15 pasture, 39 soybean, 24 urban, 33 water) |
| `data/mde.tif` | Digital elevation model |
| `data/car_imoveis.geojson` | Rural properties with registry code and status |
| `data/areas_protegidas.geojson` | Protected Area and Indigenous Land |
| `data/hidrografia.geojson`, `data/rodovias.geojson` | Rivers (with width) and roads |

> ⚠️ **Synthetic data** (`src/gerar_dados.py`), including fictitious CAR codes. For real data:
> [MapBiomas (land use and cover collections)](https://brasil.mapbiomas.org/) · [SICAR](https://www.car.gov.br/) · [CNUC/MMA](https://www.gov.br/mma/pt-br/assuntos/biodiversidade-e-biomas/areas-protegidas/plataforma-cnuc-1) · [FUNAI](https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas) · DEM [Copernicus GLO-30](https://dataspace.copernicus.eu/) · [ANA (hydrography)](https://metadados.snirh.gov.br/).

## ▶️ How to run
```bash
pip install -r requirements.txt
python src/gerar_dados.py
python src/analisar.py                   # minimum eligible area per property: 300 ha
python src/analisar.py --area-minima 500
```

## 🛠️ Technologies
Python · rasterio · GeoPandas · SciPy (`ndimage`) · NumPy · Matplotlib · multi-criteria analysis · Brazilian Forest Code · MapBiomas

> The code and the static charts and maps are in Portuguese, the language of the original audience; the interactive demo can be switched to English, and this page summarizes the project in English.
