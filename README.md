# Red móvil 4G LTE + 5G NR para Piura Metropolitana

Proyecto final del curso **Comunicaciones Móviles** (Universidad Nacional de Piura, Ingeniería). Docente: Ing. José Ericson Ibañez Facundo.

Se diseña, dimensiona y simula una red móvil híbrida **LTE 1800 MHz + 5G NR 3.5 GHz** para una zona urbana de diseño de **90.1 km²** (unos 520 000 habitantes), con herramientas libres: **QGIS y Python**. El repositorio contiene todo el flujo: desde la delimitación de la zona hasta el plan de radio (PCI, PRACH y áreas de seguimiento), el análisis de sensibilidad y los mapas finales.

| Entregable | Archivo |
|---|---|
| Informe (PDF, 30 páginas) | [`informe/informe_final.pdf`](informe/informe_final.pdf) |
| Fuente del informe (LaTeX) | [`informe/main.tex`](informe/main.tex) y los anexos `informe/anexo_LTE.tex`, `informe/anexo_NR.tex` |
| Excel de dimensionamiento y link budget | [`Planificacion_LinkBudget_Proyecto_Final_v5.xlsx`](Planificacion_LinkBudget_Proyecto_Final_v5.xlsx) |
| Presentación (fuente LaTeX) | [`presentacion/presentacion.tex`](presentacion/presentacion.tex) |
| Mapas finales de QGIS | carpeta [`resultados/`](resultados/) |
| Mapas y gráficos de la simulación | carpeta [`datos/mapas/`](datos/mapas/) |

## Resultados principales

**Red final**

| | LTE 1800 MHz | NR 3.5 GHz |
|---|---|---|
| Sitios en la zona de diseño | 275 (257 de dimensionamiento + 18 de reserva) | 334 |
| Sitios en la zona de cálculo (con colchón de 2 km) | 448 | 545 |
| Sectores | 1 344 | 1 635 |
| Optimización elegida | rotación de azimut de 30° y +3 dB de potencia en Z1 | rotación de 30°, tilt +2° y +3 dB de potencia en Z1 |

**Cobertura de área** (RSRP ≥ −105 dBm, con sombra log-normal σ = 8 dB; meta: 95 %)

| | LTE antes | LTE después | NR antes | NR después |
|---|---|---|---|---|
| Total | 96.51 % | **97.63 %** | 97.62 % | **98.59 %** |
| Z1 (núcleo urbano, interior de baja pérdida) | 91.51 % | 95.91 % | 94.98 % | 98.11 % |
| Z2 | 97.20 % | 97.93 % | 98.04 % | 98.70 % |
| Z3 | 96.91 % | 97.67 % | 97.77 % | 98.56 % |
| RSRP percentil 5 | −96.3 dBm | −93.3 dBm | −94.9 dBm | −91.5 dBm |
| SINR percentil 5 / 50 (carga completa) | −3.6 / 3.2 dB | −2.6 / 3.7 dB | −4.5 / 3.0 dB | −3.0 / 3.7 dB |

«Antes» es la misma red de sitios con azimut nominal; «después» es la red optimizada.

**Sensibilidad** (cobertura de área total, `datos/sensibilidad_*.csv`): LTE se mantiene sobre el 95 % en las nueve variantes. Los casos más ajustados son potencia −3 dB (95.09 %) y σ = 10 dB (95.15 %); NR tiene más holgura (mínimo 96.71 %).

| Variante | LTE | NR |
|---|---|---|
| Diseño base | 97.63 % | 98.59 % |
| σ = 6 dB | 99.26 % | 99.67 % |
| σ = 10 dB | 95.15 % | 96.71 % |
| Foliage 3 dB | 96.11 % | 97.58 % |
| Potencia −3 dB | 95.09 % | 96.88 % |
| Sin los +3 dB de Z1 | 97.23 % | 98.37 % |

![Efecto de cada supuesto sobre la cobertura](datos/mapas/tornado_sensibilidad.png)

**Monte Carlo** (300 realizaciones de la sombra): con sombra independiente la media coincide con el valor analítico (LTE 97.625 % frente a 97.626 %; NR 98.585 % frente a 98.586 %). Con sombra correlacionada de hasta 200 m, el intervalo que contiene el 95 % de las realizaciones es 96.90–98.20 % en LTE y 98.13–98.99 % en NR, y todas las realizaciones quedan sobre el 95 %.

**Plan de radio** (script `26_parametros_radio.py`)

| | LTE | NR |
|---|---|---|
| Pares de vecinas | 3 912 | 4 810 |
| Colisiones y confusiones de PCI | 0 y 0 | 0 y 0 |
| Vecinas con igual PCI mod 30 | 0 | 0 |
| PCI usados | 23 de 504 | 54 de 1 008 |
| PRACH | Ncs = 13, 838 grupos, 0 conflictos a 1 y 2 saltos | Ncs = 23, 12 grupos, 0 conflictos a 1 salto |
| Áreas de seguimiento | 9 (48–50 sitios cada una) | 12 (43–46 sitios cada una) |

**Cobertura entre nodos**: en LTE el 100 % del área tiene al menos 1 sitio, el 99.79 % al menos 2 y el 97.79 % al menos 3; en NR, 100 %, 100 % y 99.88 %.

**Interiores (O2I)**: el diseño cumple la meta en exterior (98.0 % LTE y 98.8 % NR) y en el interior del núcleo Z1 (95.9 % y 98.1 %). Con una fracción supuesta de 70 % de usuarios en interior en las tres zonas, la cobertura combinada es 72.2 % (LTE) y 75.4 % (NR).

## Mapas

| LTE | NR |
|---|---|
| ![RSRP LTE](datos/mapas/mapa_RSRP_LTE.png) | ![RSRP NR](datos/mapas/mapa_RSRP_NR.png) |
| ![SINR LTE](datos/mapas/mapa_SINR_LTE.png) | ![SINR NR](datos/mapas/mapa_SINR_NR.png) |

Mapas finales de QGIS (formato PDF y PNG):

- [`resultados/mapa_piura.png`](resultados/mapa_piura.png): SINR de LTE con los sitios por origen.
- [`resultados/mapa_piura_RSRP_LTE.png`](resultados/mapa_piura_RSRP_LTE.png): RSRP de LTE.
- [`resultados/mapa_piura_NR.png`](resultados/mapa_piura_NR.png): throughput de NR.
- [`resultados/mapa_detalle_pci_LTE.png`](resultados/mapa_detalle_pci_LTE.png): detalle de la asignación de PCI (escala 1:10 000).

## Metodología

- **Propagación**: 3GPP TR 38.901 UMa (máximo entre LOS y NLOS), antena a 30 m, sombra log-normal σ = 8 dB, foliage de 1 dB.
- **Cobertura de área**: método de Reudink/Jakes con meta de RSRP ≥ −105 dBm en al menos el 95 % del área.
- **Zonas**: Z1 núcleo denso con interior de baja pérdida (9.18 km²), Z2 (46.26 km²) y Z3 (34.56 km²). O2I en Z1: 16.647 dB (LTE) y 17.698 dB (NR).
- **Interferencia**: SINR a carga completa en todos los sectores (caso conservador); throughput con la fórmula de Shannon truncada (eficiencia 0.6).
- **Massive MIMO**: aproximado con 8 haces SSB fijos por sector.
- **Optimización**: búsqueda por etapas (tilt en Z1, tilt en el resto, rotación del azimut, potencia en Z1).

```mermaid
flowchart LR
    A["Zona, terreno y clutter<br/>scripts 01 a 17"] --> B["Malla de sitios, azimut y tilt<br/>scripts 18 a 22"]
    B --> C["RSRP, RSRQ y throughput<br/>scripts 23 a 25"]
    C --> D["Plan de radio<br/>script 26"]
    C --> E["Optimización y comparación<br/>scripts 27 y 28"]
    E --> F["Sensibilidad, Monte Carlo, O2I y SINR<br/>scripts 29, 30, 35 a 40"]
    D --> G["Exportación, QGIS y anexo<br/>scripts 31 a 34"]
    E --> G
```

## Cómo reproducirlo

Requisitos: Python 3.11 y QGIS (para el script 31).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_all.py
```

- `run_all.py` ejecuta el flujo principal (incluye los scripts 36 y 37). Los scripts 38 a 40 (sitios de reserva, tornado y Monte Carlo) se ejecutan por separado; la cabecera de cada script indica su uso.
- `31_qgis_proyecto.py` se ejecuta **dentro de la consola de Python de QGIS** y genera el proyecto `piura_final.qgz` y los mapas de `resultados/`.
- Los datos pesados (ESA WorldCover, DEM Copernicus y rásteres intermedios) están en `.gitignore`: los scripts `01_descargar_worldcover.py` y `13_descargar_dem.py` los descargan.
- Las rutas se resuelven respecto a la carpeta del repositorio. Se pueden cambiar con las variables de entorno `PIURA_BASE` y `PIURA_DATOS`.

## Estructura

```
.
├── 01_ ... 40_*.py          scripts numerados del flujo
├── run_all.py               flujo principal
├── Planificacion_LinkBudget_Proyecto_Final_v5.xlsx
├── informe/                 informe en LaTeX y PDF final
├── presentacion/            fuente de la presentación
├── resultados/              mapas finales de QGIS (PDF y PNG)
└── datos/
    ├── *.csv                salidas de la simulación (sectores, plan de radio, sensibilidad, Monte Carlo)
    ├── mapas/               mapas y gráficos de la simulación
    └── exportacion/         tablas de transmisores y capas de zonas para QGIS
```

## Alcance y supuestos declarados

- El modelo de propagación es estadístico (TR 38.901 UMa): el DEM y el clutter definen zonas y revisan la ubicación de sitios, y no se calcula difracción por relieve.
- La fracción de usuarios en interior (0.7), la dispersión de retardo del PRACH (T_ds = 1 µs, con sensibilidad a 0.5, 1, 2 y 5 µs), la distancia de correlación de la sombra en Monte Carlo y el umbral de referencia de SINR de −6.7 dB son supuestos de planificación.
- La pérdida adicional por clutter y los +3 dB de potencia en Z1 son supuestos para contrastar con mediciones de campo y con el límite de potencia del operador.
- En el PRACH de NR, el valor Ncs = 46 se contrastó con la tabla 6.3.3.1-7 de TS 38.211. El resto de los valores de Ncs, y las tablas de TS 36.211, provienen de fuentes secundarias y quedan por contrastar con la especificación.
- El criterio mod 4 de NR es un criterio de planificación; su respaldo normativo queda por verificar.
- El TAC de cada área de seguimiento es un identificador provisional; el valor real lo define el operador.
- Pendiente como trabajo futuro: calibrar el modelo con mediciones de campo, incorporar DEM y clutter punto a punto, y simular haces de datos dinámicos y MU-MIMO.

## Licencia y cita

Consulta [`LICENSE`](LICENSE) y [`CITATION.cff`](CITATION.cff).

Mapas base © colaboradores de OpenStreetMap. Cobertura del suelo: ESA WorldCover 2021. Modelo digital de elevación: Copernicus GLO-30.
