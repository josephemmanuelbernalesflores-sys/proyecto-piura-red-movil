<div align="center">

# Red móvil 4G LTE + 5G NR para Piura Metropolitana

**Planificación, dimensionamiento y simulación de cobertura con QGIS, Python y Excel**

![QGIS](https://img.shields.io/badge/QGIS-3.44-589632?logo=qgis&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Modelo](https://img.shields.io/badge/3GPP-TR%2038.901%20UMa-1C7C8C)
![CRS](https://img.shields.io/badge/CRS-EPSG%3A32717-0B2540)
![Bandas](https://img.shields.io/badge/LTE%201800%20MHz%20%2B%20NR%203500%20MHz-F2A33A)

Proyecto final del curso **Comunicaciones Móviles** · Universidad Nacional de Piura · Ciclo X<br>
Docente: Ing. José Ericson Ibañez Facundo · **Grupo 7**

<img src="QGIS_FINAL.png" alt="Zona de diseño y sitios en QGIS" width="780">

</div>

## Contenido

1. [Resumen](#resumen)
2. [Resultados principales](#resultados-principales)
3. [Mapas de resultados](#mapas-de-resultados)
4. [Metodología](#metodología)
5. [Cobertura entre nodos](#cobertura-entre-nodos)
6. [Estructura del repositorio](#estructura-del-repositorio)
7. [Scripts](#scripts)
8. [Datos y herramientas](#datos-y-herramientas)
9. [Cómo reproducir](#cómo-reproducir)
10. [Alcance y supuestos de diseño](#alcance-y-supuestos-de-diseño)
11. [Trabajo futuro](#trabajo-futuro)
12. [Equipo](#equipo)
13. [Referencias](#referencias)

## Resumen

Se diseñó una red celular híbrida para la zona urbana de Piura Metropolitana: **4G LTE en 1800 MHz** (capa de cobertura) y **5G NR en 3.5 GHz con Massive MIMO** (capa de capacidad). La zona de diseño es de **90.1 km²** con unos **520 000 habitantes**, y el objetivo es **RSRP ≥ −105 dBm en al menos el 95 % del área**.

El trabajo cubre el ciclo completo de planificación: zonificación con datos abiertos, balance de enlace, dimensionamiento de sitios, simulación de RSRP, SINR, RSRQ y throughput píxel a píxel (malla de 25 m), optimización por etapas, plan de parámetros de radio (PCI, PRACH, Timing Advance, Tracking Areas) y análisis de sensibilidad. Todo se hizo con herramientas libres y es reproducible desde los scripts de este repositorio.

> El informe técnico (PDF) y la presentación se entregan por separado; su código LaTeX está en [`informe/`](informe/) y [`presentacion/`](presentacion/).

## Resultados principales

Zona de diseño, red optimizada.

| Indicador | LTE 1800 | NR 3500 |
|---|---|---|
| Sitios en la zona de cálculo (dentro de la zona de diseño) | 410 (237) | 533 (322) |
| Sectores simulados | 1 230 | 1 599 |
| Radio de celda exterior (38.901 UMa) | 573 m | 514 m |
| Enlace limitante | Bajada (MAPL 126.46 dB) | Subida (MAPL 130.38 dB) |
| Cobertura de área con RSRP ≥ −105 dBm (con sombra) | **96.6 %** | **98.4 %** |
| Área con probabilidad puntual ≥ 90 % | 93.3 % | 99.0 % |
| RSRP percentiles 5 / 50 / 95 (dBm) | −95.1 / −88.2 / −78.6 | −92.0 / −85.4 / −71.8 |
| SINR percentil 5 (carga completa) | −2.6 dB | −3.1 dB |
| Colisiones / confusiones de PCI | 0 / 0 | 0 / 0 |
| Tracking Areas | 9 | 12 |

**Efecto de la optimización por etapas** (tilt en Z1, tilt en el resto, rotación de azimut de 30°, +3 dB de potencia en Z1):

| Cobertura RSRP ≥ −105 dBm | Antes | Después |
|---|---|---|
| LTE, zona de diseño | 94.87 % | 96.57 % |
| LTE, Z1 | 91.2 % | 95.3 % |
| NR, zona de diseño | 97.31 % | 98.38 % |
| NR, Z1 | 95.0 % | 98.1 % |

**Sensibilidad de LTE** (cobertura de área): base 96.57 %, σ = 10 dB 93.76 %, foliage de 3 dB 94.59 %, −3 dB de potencia 93.32 %. LTE es la capa con menor margen; NR conserva holgura. Los resultados completos están en `datos/sensibilidad_*.csv`.

## Mapas de resultados

| RSRP LTE 1800 | RSRP NR 3500 |
|---|---|
| ![RSRP LTE](datos/mapas/mapa_RSRP_LTE.png) | ![RSRP NR](datos/mapas/mapa_RSRP_NR.png) |
| **SINR LTE 1800** | **SINR NR 3500** |
| ![SINR LTE](datos/mapas/mapa_SINR_LTE.png) | ![SINR NR](datos/mapas/mapa_SINR_NR.png) |
| **Mejor servidor LTE** | **Mejor servidor NR** |
| ![Servidor LTE](datos/mapas/mapa_servidor_LTE.png) | ![Servidor NR](datos/mapas/mapa_servidor_NR.png) |

Más mapas (RSRQ, throughput, histogramas, CDF y comparación antes/después) en [`datos/mapas/`](datos/mapas/).

## Metodología

```mermaid
flowchart LR
    A["Datos abiertos<br/>WorldCover · DEM · OSM"] --> B["Zonificación<br/>Z1 · Z2 · Z3"]
    B --> C["Balance de enlace<br/>(Excel)"]
    C --> D["Malla de sitios<br/>azimut y tilt iniciales"]
    D --> E["Simulación RF<br/>RSRP · SINR · RSRQ · throughput"]
    E --> F{"¿Cobertura<br/>≥ 95 %?"}
    F -- No --> G["Optimización<br/>tilt · azimut · potencia"]
    G --> E
    F -- Sí --> H["Plan de radio<br/>PCI · PRACH · TA"]
    H --> I["KPIs, sensibilidad<br/>e informe"]
```

**Modelo de propagación.** 3GPP TR 38.901 UMa: pérdida = máx(LOS, NLOS′), antena a 30 m, usuario a 1.5 m, sombra log-normal. En la zona más densa (Z1) se añade la pérdida de penetración O2I: 16.6 dB en LTE y 17.7 dB en NR, con σ = 9.13 dB. COST-231 Hata se usó solo como contraste. La cobertura de área se calcula con el enfoque de Reudink/Jakes.

**Zonas.** Z1 (9.2 km², O2I), Z2 (46.3 km²) y Z3 (34.6 km²). Los resultados se reportan sobre la zona de diseño (90.1 km²); el cálculo se hace sobre 196.7 km² (diseño + 2 km de borde) para incluir la interferencia de los sitios vecinos.

**Simulación.** RSRP por píxel; SINR a carga completa (caso más exigente) con ruido −174 dBm/Hz + ancho de banda + 7 dB; RSRQ derivado del SINR; throughput con el límite de Shannon con eficiencia 0.6, acotado a 4.4 bit/s/Hz (LTE) y 7.4 bit/s/Hz (NR). El Massive MIMO de NR se aproxima con 8 haces SSB fijos por sector (subarreglo 4×4, 21 dBi).

**Plan de radio.** PCI = 3·N_ID¹ + N_ID² asignado con coloreo de grafo resuelto con un solucionador SAT (0 colisiones y 0 confusiones); raíces PRACH y Ncs; Tracking Areas por k-means (9 en LTE y 12 en NR).

## Cobertura entre nodos

La cobertura entre nodos describe qué pasa en la zona donde se encuentran dos sitios vecinos: si hay continuidad de servicio, cuánto se solapan las celdas y a qué distancia están los sitios entre sí. Se midió con [`35_cobertura_entre_nodos.py`](35_cobertura_entre_nodos.py), que usa el mismo modelo que la simulación principal pero guarda, en cada píxel, el **mejor y el segundo mejor sitio** (distintos entre sí).

| Indicador | Qué mide |
|---|---|
| Multiplicidad de cobertura | Cuántos sitios distintos llegan con RSRP ≥ −105 dBm en cada punto (1, 2, 3 o más) |
| Zona de frontera | Porcentaje del área donde el mejor y el segundo sitio están a menos de 3 dB y a menos de 6 dB |
| Solape útil de traspaso | Área donde el segundo sitio también supera −105 dBm y está a menos de 6 dB del mejor |
| Distancia entre sitios (ISD) | Distancia de cada sitio a su vecino más cercano y ISD hexagonal equivalente |

**Resultados** (zona de diseño de 90.13 km², sin sombra log-normal; con sombra la cobertura de área es 96.6 % en LTE y 98.4 % en NR):

| Indicador | LTE 1800 | NR 3500 |
|---|---|---|
| Área cubierta por al menos 1 sitio (RSRP ≥ −105 dBm) | 100 % | 100 % |
| Área cubierta por al menos 2 sitios distintos | 99.78 % | 100 % |
| Área cubierta por al menos 3 sitios distintos | 93.72 % | 99.87 % |
| Área con un solo sitio | 0.22 % | 0.00 % |
| Zona de frontera (mejor y segundo sitio a menos de 3 dB) | 19.33 % | 19.15 % |
| Zona de frontera (a menos de 6 dB) | 36.44 % | 35.75 % |
| Solape útil de traspaso (segundo sitio ≥ −105 dBm y a menos de 6 dB) | 36.43 % | 35.75 % |
| Diferencia mediana entre el mejor y el segundo sitio | 8.62 dB | 8.83 dB |
| Doble cobertura en Z1 / Z2 / Z3 | 99.10 / 99.90 / 99.80 % | 99.96 / 100 / 100 % |

**Distancia entre sitios.** La red tiene dos separaciones típicas. La mitad o más de los sitios (la zona densa, Z1) está a unos **292 m (LTE)** y **245 m (NR)** del vecino más cercano; en el resto de la zona de diseño, a unos **850 m (LTE, percentil 95: 852 m)** y **770 m (NR, percentil 95)**. Estos valores coinciden con 1.5 veces el radio de celda del balance de enlace (interior de Z1: 195 m en LTE y 164 m en NR; exterior: 573 m y 514 m), que es la relación entre distancia entre sitios y radio para sitios de tres sectores. La densidad global es de 2.63 sitios/km² en LTE y 3.57 sitios/km² en NR (ISD hexagonal equivalente: 663 m y 569 m).

**Lectura.** Todo el área de diseño recibe señal utilizable de al menos dos sitios, y cerca del 36 % del área está en zona de traspaso, lo que da continuidad de servicio entre nodos. El solape es amplio, sobre todo en LTE: parte de esa señal de los sitios vecinos actúa como interferencia, y es una de las razones de que el SINR del percentil 5 sea negativo a carga completa.

Para reproducirlo:

```powershell
python 35_cobertura_entre_nodos.py LTE
python 35_cobertura_entre_nodos.py NR
```

## Estructura del repositorio

```text
.
├── 01_… a 22_…              Preparación GIS: uso del suelo, zona de diseño, DEM, zonas y sitios
├── 23_rsrp.py               RSRP, SINR y servidor por píxel
├── 24_mapas.py              Mapas de resultados
├── 25_rsrq_thr.py           RSRQ y throughput
├── 26_parametros_radio.py   PCI, PRACH, Timing Advance y Tracking Areas
├── 27_optimizar.py          Optimización por etapas
├── 28_comparar.py           Comparación antes/después
├── 29_sensibilidad.py       Análisis de sensibilidad
├── 30_informe_cobertura.py  Informe de cobertura por rangos
├── 31_qgis_proyecto.py      Proyecto de QGIS limpio
├── 32_rasters_vista.py      Rasters de vista para QGIS
├── 33_exportar_datos.py     Exporta sitios y transmisores en CSV
├── 34_anexo_latex.py        Tabla de sitios para el informe
├── 35_cobertura_entre_nodos.py  Solape, doble cobertura y distancia entre sitios
├── Planificacion_LinkBudget_Proyecto_Final_v5.xlsx
├── flujo_metodologico.png / .svg
├── datos/
│   ├── mapas/               Mapas y gráficos de resultados (PNG)
│   ├── exportacion/         Sitios, transmisores y zonas en CSV / shapefile
│   └── *.csv                Plan de radio, optimización, sensibilidad, cobertura
├── informe/                 Código LaTeX del informe y anexos
└── presentacion/            Código LaTeX de la presentación
```

## Scripts

| Etapa | Scripts | Resultado |
|---|---|---|
| Preparación GIS | `01`–`22` | Zona de diseño, DEM, zonas Z1/Z2/Z3, malla de sitios, azimut y tilt iniciales |
| Simulación | `23`, `24`, `25` | RSRP, SINR, RSRQ, throughput y mapas |
| Plan de radio | `26` | PCI, PRACH, TA y TAC |
| Optimización | `27`, `28`, `29` | Mejora por etapas, comparación y sensibilidad |
| Resultados | `30`, `31`, `32`, `33`, `34` | Informe de cobertura, proyecto QGIS, exportación y anexo |
| Cobertura entre nodos | `35` | Multiplicidad, zona de frontera y distancia entre sitios |

El **Excel** (`Planificacion_LinkBudget_Proyecto_Final_v5.xlsx`) contiene el balance de enlace con fórmulas, las hojas de simulación y optimización, el plan de radio, la auditoría de verificaciones y la hoja de supuestos declarados del modelo.

## Datos y herramientas

| Elemento | Fuente |
|---|---|
| Uso del suelo | ESA WorldCover 2021 v200 (10 m) |
| Relieve | Copernicus GLO-30 (modelo de superficie, incluye edificios y vegetación) |
| Cartografía | OpenStreetMap |
| Sistema de referencia | WGS 84 / UTM 17S (EPSG:32717), malla de cálculo de 25 m |
| Software | QGIS 3.44; Python 3.11 con numpy, scipy, pandas, matplotlib, rasterio, geopandas, pyproj, shapely, networkx, python-sat, scikit-learn y openpyxl |

## Cómo reproducir

1. Crear y activar un entorno virtual de Python 3.11 e instalar las dependencias:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Regenerar los datos pesados. Los rasters (`.tif`) y capas `.gpkg` **no están en el repositorio** por su tamaño. Se obtienen ejecutando los scripts `01`–`22` (descargan ESA WorldCover 2021 y Copernicus GLO-30 y los remuestrean a 25 m en EPSG:32717) y quedan en `datos/`.
3. Ejecutar la simulación con el script maestro:

   ```powershell
   python run_all.py --lista      # muestra los pasos
   python run_all.py --todo       # 23-26, optimización 27, repetición 23-26 y luego 28-30 y 35
   ```

Todas las rutas son relativas a la carpeta del repositorio. Se pueden cambiar con las variables de entorno `PIURA_BASE` (carpeta del proyecto) y `PIURA_DATOS` (carpeta de datos). La semilla aleatoria del plan de radio está fija (`seed = 1` en `26_parametros_radio.py`).

## Alcance y supuestos de diseño

**Enfoque de modelado**
- Propagación estadística según 3GPP TR 38.901 UMa, el modelo de referencia para planificación a nivel de ciudad. El DEM y el uso del suelo definen las zonas Z1/Z2/Z3 y la revisión de sitios.
- Massive MIMO de NR representado con 8 haces SSB fijos por sector, un modelo estándar para la capa de difusión.
- Las pérdidas por clutter, los +3 dB de potencia en Z1 y el diagrama vertical de LTE son supuestos de diseño declarados en el informe y en el Excel.

**Robustez de los resultados**
- El análisis de sensibilidad (σ = 10 dB, foliage de 3 dB, −3 dB de potencia) mantiene la cobertura de LTE entre 93.3 % y 94.6 %; los resultados de LTE y NR están en `datos/sensibilidad_*.csv`.
- El plan de radio fue verificado por script: 0 colisiones y 0 confusiones de PCI en LTE y NR.

## Trabajo futuro
- Calibrar el modelo con mediciones de drive test en Piura.
- Incorporar MU-MIMO y beamforming dinámico en NR.
- Contrastar con las tablas de TS 38.211 la regla mod 4 de NR, el Ncs y los grupos PRACH, y el número máximo de SSB.
- Modelar la pérdida por clutter por píxel a partir del uso del suelo.

## Equipo

| Integrante | Código |
|---|---|
| Segundo Alexander Flores Hernandez | 1332022005 |
| Anderson Jaret Díaz Valdiviezo | 1332020048 |
| Juan Zapata La Chira | 1332019093 |
| Jesús Manuel Santiago Jiménez | 1332022117 |
| Joseph Emmanuel Bernales Flores | 1332022029 |

Universidad Nacional de Piura · Escuela de Ingeniería Electrónica y Telecomunicaciones · Noviembre de 2026.

## Referencias

- 3GPP TR 38.901, *Study on channel model for frequencies from 0.5 to 100 GHz*.
- 3GPP TS 36.211, TS 36.300, TS 38.211, TS 38.213, TS 38.300, TS 23.401 y TS 23.501.
- ITU-R M.2410, *Minimum requirements related to technical performance for IMT-2020 radio interface(s)*.
- COST Action 231, *Digital mobile radio towards future generation systems*, informe final (1999).
- W. C. Jakes (ed.), *Microwave Mobile Communications*, 1974.
- ESA WorldCover 2021 v200 · Copernicus GLO-30 DEM · OpenStreetMap.
