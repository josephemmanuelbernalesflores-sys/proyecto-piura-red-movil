"""33_exportar_datos.py  -- se ejecuta en VS Code (terminal).
Arma la carpeta datos\\exportacion\\ con todo lo necesario para reutilizar los mismos sitios y la misma zona en otras herramientas (GIS, simuladores):
  sitios y transmisores (CSV, coordenadas UTM 17S y lon/lat), parametros de red, zonas (shapefile), DEM y clutter (GeoTIFF) y un LEEME.
No modifica nada de lo existente. Al importar en otra herramienta, hay que mapear las columnas y revisar unidades y sistema de coordenadas."""
import os, shutil
import numpy as np, pandas as pd, rasterio
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
D = os.environ.get("PIURA_DATOS", _DATOS)
OUT = os.path.join(D, "exportacion"); os.makedirs(os.path.join(OUT, "zonas"), exist_ok=True); os.makedirs(os.path.join(OUT, "raster"), exist_ok=True)
try:
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:32717", "EPSG:4326", always_xy=True)
except Exception:
    tr = None
# parametros de red (los mismos de 23_rsrp.py y del Excel)
RED = {"LTE": dict(banda="LTE 1800 MHz", frec_GHz=1.8, ptx_dbm=46.0, ganancia_dBi=18.0, perdida_feeder_dB=0.5, ancho_banda_MHz=18.0, RB=100, SCS_kHz=15, NF_UE_dB=7.0),
       "NR": dict(banda="NR 3.5 GHz C-Band", frec_GHz=3.5, ptx_dbm=53.0, ganancia_dBi=21.0, perdida_feeder_dB=0.0, ancho_banda_MHz=98.28, RB=273, SCS_kHz=30, NF_UE_dB=7.0)}
dem = None
try:
    dem = rasterio.open(os.path.join(D, "dem_calculo_utm25.tif"))
except Exception:
    print("AVISO: no se pudo abrir dem_calculo_utm25.tif; se omite la altitud del terreno")
for tech in ("LTE", "NR"):
    f_sec = os.path.join(D, "sectores_%s.csv" % tech); f_par = os.path.join(D, "parametros_radio_%s.csv" % tech)
    if not (os.path.exists(f_sec) and os.path.exists(f_par)):
        print("falta sectores o parametros_radio de", tech, "-> se omite"); continue
    sec = pd.read_csv(f_sec); par = pd.read_csv(f_par)
    cols_par = [c for c in par.columns if c not in sec.columns or c == "sector_id"]
    t = sec.merge(par[cols_par], on="sector_id", how="left")
    if "lon" not in t.columns and tr is not None:
        t["lon"], t["lat"] = tr.transform(t["x_utm"].values, t["y_utm"].values)
    if "ptx_dbm" not in t.columns:
        t["ptx_dbm"] = RED[tech]["ptx_dbm"]
    # sitios
    s = t.groupby("sitio_id").agg(x_utm=("x_utm", "first"), y_utm=("y_utm", "first"), zona=("zona", "first"), altura_antena_m=("altura_m", "first")).reset_index()
    if "lon" in t.columns:
        ll = t.groupby("sitio_id")[["lon", "lat"]].first().reset_index(); s = s.merge(ll, on="sitio_id")
    s.insert(0, "nombre_sitio", ["%s_%04d" % (tech, i) for i in s["sitio_id"]])
    if dem is not None:
        vals = np.array([v[0] for v in dem.sample(zip(s["x_utm"], s["y_utm"]))], float)
        s["altitud_terreno_m_DSM"] = np.where(vals > -9000, vals, np.nan).round(1)   # DSM Copernicus (incluye edificios): referencial
    s.to_csv(os.path.join(OUT, "%s_sitios.csv" % tech), index=False, encoding="utf-8-sig")
    # transmisores
    t["nombre_sitio"] = ["%s_%04d" % (tech, i) for i in t["sitio_id"]]
    t["nombre_transmisor"] = t["nombre_sitio"] + "_S" + t["sector"].astype(str)
    t["tilt_total_deg"] = t["tilt_elec_deg"] + t["tilt_mec_deg"]
    for k in ("frec_GHz", "ganancia_dBi", "perdida_feeder_dB", "ancho_banda_MHz"):
        t[k] = RED[tech][k]
    orden = ["nombre_transmisor", "nombre_sitio", "sector", "zona", "x_utm", "y_utm", "lon", "lat", "altura_m", "azimut_deg", "tilt_mec_deg", "tilt_elec_deg", "tilt_total_deg",
             "ptx_dbm", "frec_GHz", "ganancia_dBi", "perdida_feeder_dB", "ancho_banda_MHz"] + [c for c in ("PCI", "N_ID1", "N_ID2", "PRACH_raiz_logica", "PRACH_raices", "PRACH_grupo", "TA", "TAC") if c in t.columns]
    t[[c for c in orden if c in t.columns]].to_csv(os.path.join(OUT, "%s_transmisores.csv" % tech), index=False, encoding="utf-8-sig")
    print("%s: %d sitios, %d transmisores" % (tech, len(s), len(t)))
pd.DataFrame([dict(tecnologia=k, **v) for k, v in RED.items()]).to_csv(os.path.join(OUT, "parametros_red.csv"), index=False, encoding="utf-8-sig")
# zonas
try:
    import geopandas as gpd
    ruta = os.path.join(D, "zona_urbana_piura.gpkg")
    for capa, nom in (("urbana_diseno", "zona_diseno"), ("calculo_2km", "zona_calculo")):
        try:
            g = gpd.read_file(ruta, layer=capa)
            g.to_file(os.path.join(OUT, "zonas", nom + ".shp")); print("zona:", nom)
        except Exception as e:
            print("AVISO: no se pudo exportar", capa, "->", e)
    zz = os.path.join(D, "zonas_auto.gpkg")
    if os.path.exists(zz):
        gpd.read_file(zz).to_file(os.path.join(OUT, "zonas", "zonas_Z1_Z2_Z3.shp")); print("zona: zonas_Z1_Z2_Z3")
except Exception as e:
    print("AVISO: geopandas no disponible o fallo:", e)
# rasters
for r in ("dem_calculo_utm25.tif", "clutter_utm25.tif"):
    if os.path.exists(os.path.join(D, r)):
        shutil.copy(os.path.join(D, r), os.path.join(OUT, "raster", r))
pd.DataFrame([(10, "Arbolado"), (20, "Arbustos"), (30, "Pastizal"), (40, "Cultivos"), (50, "Construido"), (60, "Suelo desnudo / arido"), (70, "Nieve y hielo"), (80, "Agua"), (90, "Humedal herbaceo"), (95, "Manglar"), (100, "Musgo y liquen")],
             columns=["codigo_ESA_WorldCover", "clase"]).to_csv(os.path.join(OUT, "raster", "clutter_clases.csv"), index=False, encoding="utf-8-sig")
LEEME = """DATOS EXPORTADOS - Piura Metropolitana (LTE 1800 MHz + NR 3.5 GHz)
=================================================================
Sistema de coordenadas de TODO el paquete: WGS84 / UTM zona 17 Sur (EPSG:32717). Las tablas traen tambien lon/lat (EPSG:4326).
Resolucion de los rasters: 25 m.

CONTENIDO
  LTE_sitios.csv, NR_sitios.csv                 sitios (nombre, X/Y UTM, lon/lat, altura de antena, altitud DSM referencial)
  LTE_transmisores.csv, NR_transmisores.csv     sectores: azimut, tilt mecanico y electrico, potencia, frecuencia, ganancia, PCI, PRACH, TA
  parametros_red.csv                            potencia, ganancia, perdidas, ancho de banda, RB, SCS, figura de ruido
  zonas\\zona_diseno.shp                         zona de diseno (90 km2): sobre ella se reportan las metricas
  zonas\\zona_calculo.shp                        zona de calculo (diseno + 2 km de colchon)
  zonas\\zonas_Z1_Z2_Z3.shp                      zonas de densidad de la simulacion GIS
  raster\\dem_calculo_utm25.tif                  DSM Copernicus GLO-30 remuestreado a 25 m (incluye edificios)
  raster\\clutter_utm25.tif + clutter_clases.csv ESA WorldCover 2021 a 25 m (codigos de clase)

PARAMETROS DE LA SIMULACION EN PYTHON (para reproducir o contrastar los resultados)
  Modelo de propagacion: 3GPP TR 38.901 UMa (LOS/NLOS, se toma la mayor perdida), validez 10 m - 5 km. Altura de usuario 1.5 m. Antenas a 30 m.
  Perdida O2I (solo Z1): LTE 16.647 dB, NR 17.698 dB. Foliage: 1 dB en toda la zona. Sombra log-normal: sigma 8 dB (Z1: 9.13 dB).
  Umbral de cobertura: RSRP >= -105 dBm. Metrica principal: cobertura de area con sombra >= 95 %.
  Diagrama de antena: LTE sector 65 grados; NR con 8 haces SSB fijos por sector (aproximacion de Massive MIMO).
  Interferencia: SINR con carga completa (pesimista); carga del Excel LTE 46.6 %, NR 2.5 %.
  Optimizacion aplicada: rotacion de azimut +30 grados, tilt Z1 -2 (LTE) / +2 (NR), +3 dB de potencia en Z1 (SUPUESTO).

RESULTADOS DE REFERENCIA DE LA SIMULACION GIS (para contrastar): ver hojas Optimizacion_GIS y Plan_Radio_GIS del Excel v5.

NOTA: al importar estas tablas en otra herramienta, mapea las columnas y revisa las unidades (tilt electrico, potencia) y el sistema de coordenadas.
"""
open(os.path.join(OUT, "LEEME.txt"), "w", encoding="utf-8").write(LEEME)
print("Paquete listo en:", OUT)
