# Planificación, dimensionamiento y simulación de una red móvil 4G LTE + 5G NR — Piura Metropolitana

Proyecto final del curso **Comunicaciones Móviles** (Universidad Nacional de Piura, Escuela de Ingeniería Electrónica y Telecomunicaciones).
Docente: Ing. José Ericson Ibañez Facundo.

Red híbrida **4G LTE (1800 MHz)** + **5G NR (3.5 GHz, Massive MIMO)** para Piura Metropolitana
(zona de diseño de 90.1 km², ~520 000 habitantes). Todo el trabajo usa herramientas libres: **QGIS** y **Python**, más una hoja de **Excel** con el balance de enlace.

## Resultados principales (zona de diseño, red optimizada)

| Indicador | LTE 1800 | NR 3500 |
|---|---|---|
| Sitios en la zona de cálculo (en la zona de diseño) | 410 (237) | 533 (322) |
| Radio de celda de diseño en exterior (38.901 UMa) | 573 m | 514 m |
| Cobertura de área con RSRP ≥ −105 dBm (con sombra) | 96.6 % | 98.4 % |
| Área con probabilidad puntual ≥ 90 % | 93.3 % | 99.0 % |
| SINR percentil 5 (carga completa) | −2.6 dB | −3.1 dB |
| Colisiones / confusiones de PCI | 0 / 0 | 0 / 0 |
| Tracking Areas | 9 | 12 |

Los supuestos del modelo y su análisis de sensibilidad están en la hoja `Limitaciones` del Excel y en la sección 8.6 del informe.

## Estructura

| Elemento | Descripción |
|---|---|
| `01_…` a `20_…` | Preparación GIS: uso del suelo (WorldCover), zona urbana de diseño, DEM, zonas Z1/Z2/Z3, malla de sitios y revisión de sitios |
| `22_azimut_tilt.py` | Azimuts y tilts iniciales |
| `23_rsrp.py` | RSRP, SINR y servidor píxel a píxel (3GPP TR 38.901 UMa, O2I en Z1, 8 haces SSB en NR) |
| `24_mapas.py`, `25_rsrq_thr.py` | Mapas, RSRQ y throughput |
| `26_parametros_radio.py` | PCI (coloreo SAT), raíces PRACH, Timing Advance y Tracking Areas |
| `27_optimizar.py` | Optimización por etapas (tilt, azimut, potencia en Z1) |
| `28_comparar.py`, `29_sensibilidad.py`, `30_informe_cobertura.py` | Antes/después, sensibilidad e informe de cobertura |
| `31_qgis_proyecto.py`, `32_rasters_vista.py` | Proyecto de QGIS limpio (se ejecuta en la consola Python de QGIS) |
| `33_paquete_atoll.py` | Exporta sitios y transmisores en CSV para otras herramientas |
| `34_anexo_latex.py` | Genera la tabla de sitios del informe |
| `Planificacion_LinkBudget_Proyecto_Final_v5.xlsx` | Balance de enlace con fórmulas, hojas de simulación, optimización, sensibilidad, plan de radio, auditoría y limitaciones |
| `flujo_metodologico.png/.svg` | Diagrama de flujo metodológico |
| `datos/mapas/` | Mapas y gráficos de resultados |
| `datos/*.csv` | Resultados: plan de radio, optimización, sensibilidad, comparación, cobertura |
| `informe/` | Código LaTeX del informe |

## Datos y herramientas

- Uso del suelo: ESA WorldCover 2021 v200 (10 m).
- Relieve: Copernicus GLO-30 (modelo de superficie, incluye edificios y vegetación).
- Cartografía: OpenStreetMap.
- Sistema de referencia: WGS 84 / UTM 17S (EPSG:32717); malla de cálculo de 25 m.
- Software: QGIS 3.44, Python 3.11 (numpy, scipy, pandas, matplotlib, rasterio, geopandas, pyproj, shapely, networkx, python-sat, scikit-learn, openpyxl).

## Cómo reproducir

1. Crear el entorno e instalar los paquetes de la lista anterior (`pip install …`).
2. Colocar los datos de entrada en `datos/` (los rasters y capas `.gpkg` **no están en el repositorio** por su tamaño; se regeneran con los scripts 01–22).
3. Ejecutar en orden: `23_rsrp.py`, `24_mapas.py`, `25_rsrq_thr.py`, `26_parametros_radio.py`, `27_optimizar.py` y de nuevo 23–26, luego 28–30.

> Los scripts se ejecutaron en Windows (PowerShell) en la carpeta del proyecto. Las rutas por defecto (`E:\proyecto_piura\datos`) se pueden cambiar con la variable de entorno `PIURA_DATOS`.

## Alcance del modelo y trabajo futuro

**Enfoque de modelado**
- Propagación estadística según 3GPP TR 38.901 UMa (UMa LOS/NLOS, sombra log-normal y pérdida O2I en la zona más densa), el modelo de referencia para planificación a nivel de ciudad. El DEM y el uso del suelo definen las zonas Z1/Z2/Z3 y la revisión de sitios.
- Massive MIMO de NR representado con 8 haces SSB fijos por sector (4×4, 21 dBi), un modelo de cobertura estándar para la capa de difusión.
- Pérdidas por clutter, +3 dB de potencia en Z1 y diagrama vertical de LTE se declaran como supuestos de diseño en el informe y en el Excel.

**Robustez de los resultados**
- El análisis de sensibilidad (σ = 10 dB, foliage de 3 dB, −3 dB de potencia) muestra que la cobertura de LTE se mantiene en 93.3–94.6 % ante variaciones de los parámetros más inciertos (resultados completos de LTE y NR en `datos/sensibilidad_*.csv`).
- Plan de radio verificado por script: 0 colisiones y 0 confusiones de PCI en LTE y NR.

**Líneas de trabajo futuro**
- Calibrar el modelo con mediciones de drive test en Piura.
- Incorporar MU-MIMO y beamforming dinámico en NR.
- Contrastar con las especificaciones 3GPP la regla mod 4 de NR, el Ncs y los grupos PRACH, y el número máximo de SSB.
- Modelar la pérdida por clutter por píxel a partir del uso del suelo.
