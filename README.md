<div align="center">

# Red móvil 4G LTE + 5G NR para Piura Metropolitana

**Planificación, dimensionamiento y simulación de cobertura con QGIS, Python y Excel**

![QGIS](https://img.shields.io/badge/QGIS-3.44-589632?logo=qgis&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Modelo](https://img.shields.io/badge/3GPP-TR%2038.901%20UMa-1C7C8C)
![CRS](https://img.shields.io/badge/CRS-EPSG%3A32717-0B2540)
![Bandas](https://img.shields.io/badge/LTE%201800%20MHz%20%2B%20NR%203500%20MHz-F2A33A)

Proyecto final del curso **Sistemas de Comunicaciones Móviles** · Universidad Nacional de Piura · Ciclo X<br>
Docente: Ing. José Ericson Ibañez Facundo · **Grupo 7**

<img src="resultados/mapa_piura.png" alt="Red LTE + NR sobre la zona de diseño de Piura" width="820">

</div>

## Contenido

1. [Resumen](#resumen)
2. [Documentos del proyecto](#documentos-del-proyecto)
3. [Resultados principales](#resultados-principales)
4. [Mejoras del proyecto](#mejoras-del-proyecto)
5. [Mapas de resultados](#mapas-de-resultados)
6. [Metodología](#metodología)
7. [Optimización](#optimización)
8. [Sensibilidad y Monte Carlo](#sensibilidad-y-monte-carlo)
9. [Penetración interior (O2I) y SINR](#penetración-interior-o2i-y-sinr)
10. [Cobertura entre nodos](#cobertura-entre-nodos)
11. [Plan de radio](#plan-de-radio)
12. [Estructura del repositorio](#estructura-del-repositorio)
13. [Cómo reproducir](#cómo-reproducir)
14. [Supuestos declarados](#supuestos-declarados)
15. [Equipo](#equipo)
16. [Referencias](#referencias)

## Resumen

Se diseñó una red celular híbrida para Piura Metropolitana: **4G LTE en 1800 MHz** (capa de cobertura) y **5G NR en 3.5 GHz** (capa de capacidad). La zona de diseño es de **90.1 km²** con unos **520 000 habitantes**, y la meta es **RSRP ≥ −105 dBm en al menos el 95 % del área**.

El trabajo recorre el ciclo completo de planificación: zonificación con datos abiertos, balance de enlace, dimensionamiento de sitios, simulación píxel a píxel (malla de 25 m), optimización, análisis de sensibilidad, Monte Carlo, plan de radio (PCI, PRACH, Timing Advance, Tracking Areas) y verificación de cobertura entre nodos. Todo se hizo con software libre (se usó QGIS y Python en lugar de Atoll, con la aceptación del docente) y se reproduce desde los scripts de este repositorio.

## Documentos del proyecto

| Documento | Ubicación |
|---|---|
| Informe técnico (PDF, 30 páginas) | [`informe/informe_final.pdf`](informe/informe_final.pdf) |
| Código LaTeX del informe y anexos | [`informe/`](informe/) |
| Balance de enlace y planificación (Excel) | [`Planificacion_LinkBudget_Proyecto_Final_v5.xlsx`](Planificacion_LinkBudget_Proyecto_Final_v5.xlsx) |
| Presentación (código LaTeX) | [`presentacion/`](presentacion/) |
| Mapas de gran formato (PNG y PDF) | [`resultados/`](resultados/) |
| Mapas y gráficos de análisis | [`datos/mapas/`](datos/mapas/) |

## Resultados principales

Zona de diseño, red final optimizada.

| Indicador | LTE 1800 | NR 3500 |
|---|---|---|
| Sitios de diseño | 275 (257 + 18 de reserva) | 334 |
| Sitios con colchón de 2 km | 448 | 545 |
| Sectores | 1 344 | 1 635 |
| Cobertura de área, RSRP ≥ −105 dBm (σ = 8 dB) | **97.63 %** | **98.59 %** |
| Cobertura en Z1 (zona densa, con O2I) | 95.91 % | 98.11 % |
| Meta | 95 % | 95 % |
| Colisiones / confusiones de PCI | 0 / 0 | 0 / 0 |
| Tracking Areas | 9 | 12 |

## Mejoras del proyecto

El diseño evolucionó en varias rondas de refinamiento. Esta tabla compara la versión anterior del diseño con la red final.

| Indicador | Versión anterior | Red final |
|---|---|---|
| Sitios de diseño LTE | 237 | **275** |
| Sitios de diseño NR | 322 | **334** |
| Cobertura de área LTE (RSRP ≥ −105 dBm) | 96.6 % | **97.63 %** |
| Cobertura de área NR (RSRP ≥ −105 dBm) | 98.4 % | **98.59 %** |
| LTE con potencia −3 dB | 93.32 % | **95.09 %** |
| LTE con σ = 10 dB | 93.76 % | **95.15 %** |
| Variantes de sensibilidad analizadas | 4 | **9** |

**Qué se mejoró**

1. **Red de sitios.** Se añadieron 18 sitios de reserva en LTE (6 en Z1, 11 en Z2 y 1 en Z3) y se completó la malla con 20 sitios en LTE y 12 en NR. Con ello LTE mantiene 95 % o más en las 9 variantes de sensibilidad.
2. **Optimización.** Rotación de azimut de 30° y +3 dB de potencia en Z1 en ambas tecnologías, y tilt de +2° en Z1 para NR. En LTE se evaluaron los tilts y el valor de 0° resultó el mejor.
3. **Robustez.** Análisis de sensibilidad ampliado a 9 variantes, diagrama tornado, simulación Monte Carlo de 300 realizaciones con sombra correlacionada y validación numérica de la fórmula de Reudink (`datos/reudink_validacion.csv`).
4. **Escenarios nuevos.** Cobertura con penetración interior (O2I) por zona, criterio de SINR según la carga de la red y cobertura entre nodos (doble y triple cobertura, ISD).
5. **Plan de radio.** Asignación de N_ID¹ refinada por contacto entre sectores (criterios mod 4 y mod 6), Tracking Areas balanceadas, PRACH de NR con Ncs calculado según el radio de servicio medido, y mapas con etiquetas de PCI en QGIS.
6. **Documentación.** Informe de 30 páginas con todas las cifras actualizadas y anexos generados desde los CSV (`33_exportar_datos.py` y luego `34_anexo_latex.py`). El Excel incluye la hoja `Alcance_Supuestos` y la auditoría de verificaciones.
7. **Reproducibilidad.** `run_all.py`, dependencias con versiones fijadas en `requirements.txt`, rutas relativas en los scripts, licencia MIT y `CITATION.cff`.

## Mapas de resultados

| RSRP LTE 1800 | RSRP NR 3500 |
|---|---|
| ![RSRP LTE](datos/mapas/mapa_RSRP_LTE.png) | ![RSRP NR](datos/mapas/mapa_RSRP_NR.png) |
| **SINR LTE 1800** | **SINR NR 3500** |
| ![SINR LTE](datos/mapas/mapa_SINR_LTE.png) | ![SINR NR](datos/mapas/mapa_SINR_NR.png) |
| **RSRQ LTE 1800** | **RSRQ NR 3500** |
| ![RSRQ LTE](datos/mapas/mapa_RSRQ_LTE.png) | ![RSRQ NR](datos/mapas/mapa_RSRQ_NR.png) |
| **Throughput LTE 1800** | **Throughput NR 3500** |
| ![THR LTE](datos/mapas/mapa_THR_LTE.png) | ![THR NR](datos/mapas/mapa_THR_NR.png) |
| **Mejor servidor LTE** | **Mejor servidor NR** |
| ![Servidor LTE](datos/mapas/mapa_servidor_LTE.png) | ![Servidor NR](datos/mapas/mapa_servidor_NR.png) |
| **Multiplicidad de cobertura LTE** | **Multiplicidad de cobertura NR** |
| ![Multiplicidad LTE](datos/mapas/mapa_multiplicidad_LTE.png) | ![Multiplicidad NR](datos/mapas/mapa_multiplicidad_NR.png) |
| **Solape entre sitios LTE** | **Solape entre sitios NR** |
| ![Solape LTE](datos/mapas/mapa_solape_LTE.png) | ![Solape NR](datos/mapas/mapa_solape_NR.png) |

**Distribución del RSRP (histograma y CDF)**

| LTE 1800 | NR 3500 |
|---|---|
| ![Histograma LTE](datos/mapas/hist_LTE.png) | ![Histograma NR](datos/mapas/hist_NR.png) |
| ![CDF LTE](datos/mapas/cdf_RSRP_LTE.png) | ![CDF NR](datos/mapas/cdf_RSRP_NR.png) |

**Mapas de la red en QGIS** (gran formato, también en PDF dentro de [`resultados/`](resultados/))

| LTE | NR |
|---|---|
| ![Mapa LTE](resultados/mapa_piura.png) | ![Mapa NR](resultados/mapa_piura_NR.png) |
| ![RSRP LTE QGIS](resultados/mapa_piura_RSRP_LTE.png) | ![Detalle PCI LTE](resultados/mapa_detalle_pci_LTE.png) |

## Metodología

![Flujo metodológico](flujo_metodologico.png)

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

**Modelo de propagación.** 3GPP TR 38.901 UMa con antena a 30 m, usuario a 1.5 m y sombra log-normal (σ = 8 dB). En la zona más densa (Z1) se añade la pérdida de penetración O2I. COST-231 Hata se usó solo como contraste. La cobertura de área se calcula con el enfoque de Reudink/Jakes.

**Zonas.** Z1 (9.2 km², O2I), Z2 (46.3 km²) y Z3 (34.6 km²). Los resultados se reportan sobre la zona de diseño (90.1 km²); el cálculo se extiende 2 km más allá del borde para incluir la interferencia de los sitios vecinos.

**Simulación.** RSRP por píxel de 25 m; SINR con carga completa (caso más exigente); RSRQ derivado del SINR; throughput con el límite de Shannon (eficiencia 0.6) acotado por la eficiencia espectral máxima de cada tecnología. El Massive MIMO de NR se aproxima con 8 haces SSB fijos por sector.

## Optimización

Se aplicaron etapas sucesivas sobre la misma red de sitios. «Antes» corresponde a la red con azimut nominal.

| Cobertura RSRP ≥ −105 dBm | Antes | Después |
|---|---|---|
| LTE, zona de diseño | 96.51 % | 97.63 % |
| LTE, Z1 | 91.51 % | 95.91 % |
| NR, zona de diseño | 97.62 % | 98.59 % |
| NR, Z1 | 94.98 % | 98.11 % |

Medidas finales: rotación de azimut de 30° y +3 dB de potencia en Z1 (LTE y NR), y tilt de +2° en Z1 solo para NR. En LTE ningún tilt adicional mejoró el resultado, por lo que queda en 0°.

![Comparación LTE](datos/mapas/comparacion_LTE.png)
![Comparación NR](datos/mapas/comparacion_NR.png)

## Sensibilidad y Monte Carlo

**Sensibilidad** (9 variantes: altura de antena, σ, foliage, potencia, entre otras; detalle en `datos/sensibilidad_*.csv`):

- LTE se mantiene en **95 % o más** en las 9 variantes, con margen fino en los casos más exigentes: potencia −3 dB 95.09 % y σ = 10 dB 95.15 %.
- En Z1, LTE baja de 95 % con −3 dB de potencia, con σ = 10 dB y con foliage de 3 dB.
- NR: peor caso 96.71 %.
- Con el criterio más estricto de probabilidad puntual ≥ 90 %, LTE da 84.37 % (−3 dB), 87.69 % (σ = 10 dB) y 91.50 % (foliage de 3 dB).

![Tornado de sensibilidad](datos/mapas/tornado_sensibilidad.png)

**Monte Carlo** (300 realizaciones de la sombra): la media con sombra independiente coincide con el valor analítico. Con correlación espacial de hasta 200 m, el intervalo de confianza es 96.90–98.20 % en LTE y 98.13–98.99 % en NR; todas las realizaciones quedan en 95 % o más.

| LTE | NR |
|---|---|
| ![Monte Carlo LTE](datos/mapas/montecarlo_LTE.png) | ![Monte Carlo NR](datos/mapas/montecarlo_NR.png) |

## Penetración interior (O2I) y SINR

**O2I.** El diseño cumple la meta en exterior (98.0 % LTE, 98.8 % NR) y en el interior de Z1 (95.9 % LTE, 98.1 % NR). Al combinar exterior e interior con una fracción interior de 0.7 (supuesto), la cobertura resulta 72.17 % en LTE y 75.35 % en NR frente a la meta de 95 %; este escenario se reporta como referencia para futuras mejoras (más densificación o small cells en interiores).

**SINR** (diseño sin O2I, carga completa): SINR ≥ 0 dB en 76.97 % del área en LTE y 75.00 % en NR. Con la carga media del Excel para LTE (46.6 %), el área con SINR ≥ 0 dB sube a 97.77 %. La carga de NR del Excel (2.5 %) es solo una cota superior. El umbral de −6.7 dB es un supuesto.

## Cobertura entre nodos

Se mide con [`35_cobertura_entre_nodos.py`](35_cobertura_entre_nodos.py), que guarda en cada píxel el mejor y el segundo mejor sitio.

| Indicador | LTE 1800 | NR 3500 |
|---|---|---|
| Área con al menos 1 sitio | 100 % | 100 % |
| Área con al menos 2 sitios | 99.79 % | 100 % |
| Área con al menos 3 sitios | 97.79 % | 99.88 % |
| ISD hexagonal equivalente | 615 m | 558 m |

La distancia mediana al vecino más cercano en NR (245 m) corresponde al espaciado de la malla densa de Z1.

## Plan de radio

| Parámetro | LTE | NR |
|---|---|---|
| Colisiones / confusiones de PCI | 0 / 0 | 0 / 0 |
| PCI mod 30 | 0 % repetidos | 0 % repetidos |
| Pares de vecinos | 3 912 | 4 810 |
| PCI mod 3 repetido | 8.8 % | 7.2 % |
| PCI mod 4 repetido | n/a | 5.3 % |
| PRACH | Ncs = 13, 838 grupos | Ncs = 23, 12 grupos |
| Tracking Areas | 9 | 12 |

PCI = 3·N_ID¹ + N_ID², asignado por coloreo de grafo con un solucionador SAT. Las Tracking Areas se obtienen por k-means y quedan balanceadas.

## Estructura del repositorio

```text
.
├── 01_… a 22_…                  Preparación GIS: uso del suelo, zona de diseño, DEM, zonas y sitios
├── 23_rsrp.py                   RSRP, SINR y servidor por píxel
├── 24_mapas.py                  Mapas de resultados
├── 25_rsrq_thr.py               RSRQ y throughput
├── 26_parametros_radio.py       PCI, PRACH, Timing Advance y Tracking Areas
├── 27_optimizar.py              Optimización por etapas
├── 28_comparar.py               Comparación antes/después
├── 29_sensibilidad.py           Análisis de sensibilidad
├── 30_informe_cobertura.py      Informe de cobertura por rangos
├── 31_qgis_proyecto.py          Proyecto de QGIS limpio
├── 32_rasters_vista.py          Rasters de vista para QGIS
├── 33_exportar_datos.py         Exporta sitios y transmisores en CSV
├── 34_anexo_latex.py            Tablas de sitios para el informe
├── 35_cobertura_entre_nodos.py  Multiplicidad, solape y distancia entre sitios
├── 36_o2i_zonas.py              Cobertura con penetración interior
├── 37_sinr_criterio.py          Criterio de SINR
├── 38_reserva_robustez.py       Sitios de reserva
├── 39_tornado.py                Gráfico tornado de sensibilidad
├── 40_montecarlo.py             Simulación Monte Carlo de la sombra
├── run_all.py                   Secuencia de ejecución
├── requirements.txt             Dependencias con versiones fijadas
├── Planificacion_LinkBudget_Proyecto_Final_v5.xlsx
├── flujo_metodologico.png / .svg
├── datos/                       CSV de resultados, plan de radio, mapas y exportación
├── informe/                     Informe LaTeX, anexos y PDF final
├── presentacion/                Presentación LaTeX
└── resultados/                  Mapas de gran formato (PNG y PDF)
```

## Cómo reproducir

1. Crear un entorno de Python 3.11 e instalar las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

2. Colocar los datos de entrada en `datos/`. Los rasters (`.tif`) y capas `.gpkg` no están en el repositorio por su tamaño; se regeneran con los scripts `01`–`22`.
3. Ejecutar los scripts en el orden de [`run_all.py`](run_all.py).

La ruta de datos por defecto es la carpeta `datos/` del repositorio y se cambia con la variable de entorno `PIURA_DATOS`. El script 31 usa las librerías de QGIS, que vienen con QGIS.

## Supuestos declarados

- **T_ds = 1 µs** (dispersión de retardo) para elegir el Ncs de PRACH.
- **Fracción interior de 0.7** para el escenario O2I combinado.
- **Distancia de correlación de la sombra** de hasta 200 m en Monte Carlo.
- **Umbral de SINR de −6.7 dB.**
- **Massive MIMO de NR** aproximado con 8 haces SSB fijos por sector.
- Las pérdidas por clutter, los +3 dB de potencia en Z1 y el diagrama vertical de LTE son supuestos de diseño.

**Trabajo futuro:** calibrar el modelo con mediciones de drive test en Piura, incorporar MU-MIMO y beamforming dinámico en NR, y modelar la pérdida por clutter píxel a píxel.

## Equipo

| Integrante | Código |
|---|---|
| Segundo Alexander Flores Hernandez | 1332022005 |
| Anderson Jaret Díaz Valdiviezo | 1332020048 |
| Juan Zapata La Chira | 1332019093 |
| Jesús Manuel Santiago Jiménez | 1332022117 |
| Joseph Emmanuel Bernales Flores | 1332022029 |

Universidad Nacional de Piura · Escuela de Ingeniería Electrónica y Telecomunicaciones · Diciembre de 2026.

## Referencias

- 3GPP TR 38.901, *Study on channel model for frequencies from 0.5 to 100 GHz*.
- 3GPP TS 36.211, TS 36.300, TS 38.211, TS 38.213, TS 38.300, TS 23.401 y TS 23.501.
- ITU-R M.2410, *Minimum requirements related to technical performance for IMT-2020 radio interface(s)*.
- COST Action 231, *Digital mobile radio towards future generation systems*, informe final (1999).
- W. C. Jakes (ed.), *Microwave Mobile Communications*, 1974.
- ESA WorldCover 2021 v200 · Copernicus GLO-30 DEM · OpenStreetMap.
