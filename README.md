# 🌱 Viabilidade de Áreas para Restauração Florestal (ARR)

🇧🇷 Português · [🇺🇸 English](README.en.md)

Estudo geoespacial que responde à primeira pergunta de todo projeto de reflorestamento ou de carbono ARR (*Afforestation, Reforestation and Revegetation*): **onde estão as áreas elegíveis e quais imóveis rurais procurar primeiro?** O estudo combina uso do solo em duas datas, áreas protegidas, APPs, cadastro CAR e uma análise multicritério, tudo em raster e vetor com Python.

![Mapa de viabilidade](outputs/mapa_viabilidade.png)

## 🖥️ Demo interativa
**[Abrir a demo →](https://ailtoncastro22.github.io/demos/arr.html)**: mapa com o raster de aptidão e os imóveis CAR; ajuste a área mínima e o ranking é refeito na hora, com download da lista.

Para gerar localmente: `python src/painel_web.py` cria [`outputs/painel_arr.html`](outputs/painel_arr.html), um HTML autocontido que abre direto no navegador.

## 🎯 Desafio
Numa região de 160 mil ha, nem toda área aberta serve para um projeto de restauração com geração de créditos:
- áreas **desmatadas recentemente** não podem ser elegíveis, senão o projeto premiaria quem desmatou;
- **UCs e Terras Indígenas** ficam fora;
- **APPs degradadas** já têm restauração obrigatória por lei (Código Florestal), o que compromete a **adicionalidade**;
- o projeto precisa negociar com **imóveis com CAR regular**, com área contínua suficiente.

Depois dos filtros, falta escolher entre as áreas que sobraram, considerando custo, logística e chance de sucesso.

## ⚙️ Método
**1. Funil de elegibilidade.** Cada critério recorta a área que sobrou do anterior:

| # | Critério | Como |
|---|---|---|
| 1 | Sem floresta em 2015 **e** 2025 (≥ 10 anos) | comparação de dois mapas de uso (legenda MapBiomas) |
| 2 | Uso agropecuário (pastagem ou lavoura) | exclui água e área urbana |
| 3 | Fora de UC e Terra Indígena | rasterização dos polígonos |
| 4 | Fora de APP de rio | faixa conforme a largura do rio (30/50/100 m, Lei 12.651/2012, art. 4º) |
| 5 | Em imóvel com CAR **ativo** | rasterização do CAR com o id do imóvel |
| 6 | Manchas contínuas ≥ 50 ha **dentro do imóvel** | rotulagem de componentes conectados (`scipy.ndimage.label`) |

**2. Índice de aptidão (0–100)**, calculado só nos pixels elegíveis:

| Critério | Peso | Lógica |
|---|---|---|
| Proximidade de floresta | 30% | perto da floresta há mais sementes, regeneração e conectividade |
| Acesso (distância à estrada) | 25% | menor custo de mudas, equipe e manutenção |
| Relevo (declividade do MDE) | 25% | áreas planas: mecanização e menos erosão |
| Custo de oportunidade | 20% | pastagem custa menos para arrendar que lavoura |

As distâncias são calculadas com transformada de distância euclidiana (`distance_transform_edt`) e a declividade com o gradiente do MDE.

**3. Ranking de imóveis.** Estatística zonal por imóvel CAR (área elegível, % do imóvel, aptidão média e APP degradada), feita com `np.bincount` sobre o raster de ids, sem laço por polígono.

## 🔍 Resultados
![Funil](outputs/funil_elegibilidade.png)

- Dos **160 mil ha**, sobram **60,8 mil ha elegíveis (38%)**. O maior corte é a exigência de 10 anos sem floresta.
- **12,5 mil ha foram desmatados entre 2015 e 2025** e ficam **inelegíveis**, mesmo hoje sendo pasto.
- **1,4 mil ha de APP de rio degradada** foram separados como **passivo ambiental**. Podem ser restaurados, mas não entram no cálculo de créditos.
- **48 imóveis** têm ≥ 300 ha elegíveis. Os **10 prioritários somam 15,1 mil ha** e foram exportados em **KML e GeoJSON** para a equipe de prospecção.

| # | Imóvel (CAR) | Área (ha) | Elegível (ha) | % elegível | Aptidão |
|---|---|---|---|---|---|
| 1 | PA-1500000-13477B51F52B4322 | 1.199 | 1.094 | 91% | 88,9 |
| 2 | PA-1500000-94384A733713DBED | 1.063 | 461 | 43% | 88,1 |
| 3 | PA-1500000-57B62D116546AF4B | 2.496 | 2.285 | 92% | 87,4 |

Ranking completo em [`outputs/ranking_imoveis.csv`](outputs/ranking_imoveis.csv). O raster de aptidão está em `outputs/aptidao.tif`.

## 📐 Metodologias de referência
Os filtros do funil traduzem para o mapa critérios típicos de elegibilidade de projetos **ARR**:
- **Verra (VCS):** [VM0047 v1.1 — Afforestation, Reforestation and Revegetation](https://verra.org/methodologies/vm0047). A área não pode ter sido convertida de floresta nos 10 anos anteriores ao início do projeto (por isso a comparação 2015 × 2025) e a atividade precisa ser **adicional**, o que exclui a APP já obrigada por lei.
- **[Cercarbono](https://www.cercarbono.com/):** a metodologia **ARR (CM-LU-002)** traz requisitos equivalentes de elegibilidade de uso do solo, linha de base e adicionalidade.

> Este repositório é uma **simplificação didática** com dados sintéticos: mostra a lógica geoespacial por trás dessas etapas, mas não substitui a aplicação integral das metodologias, das ferramentas oficiais nem da validação/verificação por terceiros.

## 🗂️ Dados
| Arquivo | Conteúdo |
|---|---|
| `data/uso_2015.tif`, `data/uso_2025.tif` | Uso e cobertura, 50 m, códigos MapBiomas (3 floresta, 15 pastagem, 39 soja, 24 urbano, 33 água) |
| `data/mde.tif` | Modelo digital de elevação |
| `data/car_imoveis.geojson` | Imóveis rurais com código e situação do cadastro |
| `data/areas_protegidas.geojson` | UC e Terra Indígena |
| `data/hidrografia.geojson`, `data/rodovias.geojson` | Rios (com largura) e estradas |

> ⚠️ **Dados sintéticos** (`src/gerar_dados.py`), incluindo os códigos de CAR fictícios. Para dados reais:
> [MapBiomas (coleções de uso e cobertura)](https://brasil.mapbiomas.org/) · [SICAR](https://www.car.gov.br/) · [CNUC/MMA](https://www.gov.br/mma/pt-br/assuntos/biodiversidade-e-biomas/areas-protegidas/plataforma-cnuc-1) · [FUNAI](https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas) · MDE [Copernicus GLO-30](https://dataspace.copernicus.eu/) · [ANA (hidrografia)](https://metadados.snirh.gov.br/).

## ▶️ Como rodar
```bash
pip install -r requirements.txt
python src/gerar_dados.py
python src/analisar.py                   # área mínima elegível por imóvel: 300 ha
python src/analisar.py --area-minima 500
```

## 🛠️ Tecnologias
Python · rasterio · GeoPandas · SciPy (`ndimage`) · NumPy · Matplotlib · análise multicritério · Código Florestal · MapBiomas
