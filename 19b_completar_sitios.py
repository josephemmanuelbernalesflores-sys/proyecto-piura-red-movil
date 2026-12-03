"""Paso 19b: completa los sitios que el paso 19 elimino, hasta alcanzar el objetivo de la hoja Zonas del Excel.

Contexto: 18_malla_sitios.py genera exactamente los sitios que pide el Excel (hoja Zonas). 19_resolver_cercanos.py
elimina los sitios que quedan demasiado cerca en las fronteras entre zonas de distinto ISD, y por eso la zona de
diseno queda con menos sitios que el dimensionamiento (densificacion pendiente).
Este paso repone ese deficit con insercion de maxima separacion: en cada zona con deficit agrega sitios, uno a uno,
en el pixel de la zona que esta mas lejos de cualquier sitio existente (sin agua, humedal ni fuera de zona).
Uso:  python 19b_completar_sitios.py LTE|NR      (despues de 19; antes de 20)
Hace copia de sitios_<TECH>_ajustado.gpkg en sitios_<TECH>_ajustado_pre19b.gpkg. Es idempotente: si no hay
deficit, no cambia nada. Los sitios nuevos llevan origen = 'completado'.
"""
import os, sys, glob, shutil
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import openpyxl
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import Point

TECH = (sys.argv[1] if len(sys.argv) > 1 else "LTE").upper()
if TECH not in ("LTE", "NR"):
    sys.exit("Uso: python 19b_completar_sitios.py LTE|NR")
AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("PIURA_BASE", AQUI)
D = os.environ.get("PIURA_DATOS", os.path.join(BASE, "datos"))
COL_N = {"LTE": "J", "NR": "N"}[TECH]            # sitios finales por zona (hoja Zonas)
NO_VALIDO = {0, 80, 90}                          # WorldCover: fuera/sin dato, agua, humedal

# ---- objetivos desde el Excel ----
cand = sorted(glob.glob(os.path.join(BASE, "Planificacion_LinkBudget*.xlsx")))
if not cand:
    sys.exit("No encuentro el Excel Planificacion_LinkBudget*.xlsx en " + BASE)
zx = openpyxl.load_workbook(cand[-1], data_only=True)["Zonas"]
obj = {}
for k, r in ((1, 5), (2, 6), (3, 7)):
    n = zx["%s%d" % (COL_N, r)].value
    if n is None:
        sys.exit("El Excel no tiene valores guardados: abrelo, pulsa Ctrl+S y repite.")
    obj[k] = int(n)

# ---- sitios actuales ----
src = os.path.join(D, "sitios_%s_ajustado.gpkg" % TECH)
if not os.path.exists(src):
    sys.exit("No encuentro %s. Corre antes 18 y 19 (%s)." % (src, TECH))
g = gpd.read_file(src, layer="sitios").reset_index(drop=True)
try:
    elim = gpd.read_file(src, layer="eliminados")
except Exception:
    elim = None
if "origen" not in g.columns:
    g["origen"] = "malla"

def leer(nombre):
    with rasterio.open(os.path.join(D, nombre)) as s:
        return s.read(1), s.transform
zon, T = leer("zonas_auto_25.tif")
msk = leer("mascara_diseno_25.tif")[0] > 0
cl = leer("clutter_utm25.tif")[0]
H, W = zon.shape
xs = T.c + (np.arange(W) + 0.5) * T.a
ys = T.f + (np.arange(H) + 0.5) * T.e
valido = msk & ~np.isin(cl, list(NO_VALIDO))

print("Tecnologia: %s | Excel: %s" % (TECH, os.path.basename(cand[-1])))
print("\nZona | objetivo | antes | agregados | despues")
xy = np.column_stack([g["x_utm"].values, g["y_utm"].values]).astype(float)
nuevos = []
tr = Transformer.from_crs(32717, 4326, always_xy=True)
sig_id = int(g["id"].max()) + 1
for k in (1, 2, 3):
    antes = int((g["zona"] == k).sum())
    falta = obj[k] - antes
    if falta <= 0:
        print("  Z%d | %8d | %5d | %9d | %7d" % (k, obj[k], antes, 0, antes))
        continue
    rr, cc = np.where(valido & (zon == k))
    px = np.column_stack([xs[cc], ys[rr]])
    dmin = cKDTree(xy).query(px)[0]
    isd_k = float(g.loc[g["zona"] == k, "isd_m"].median())
    altura = float(g.loc[g["zona"] == k, "altura_m"].iloc[0])
    for _ in range(falta):
        i = int(np.argmax(dmin))
        x, y = round(float(px[i, 0]), 1), round(float(px[i, 1]), 1)
        d_i = float(dmin[i])
        lon, lat = tr.transform(x, y)
        nuevos.append(dict(id=sig_id, zona=k, isd_m=round(isd_k, 1), altura_m=altura, x_utm=x, y_utm=y, cerca=0,
                           lon=round(lon, 6), lat=round(lat, 6), origen="completado", geometry=Point(x, y)))
        print("      + sitio %d en Z%d (%.1f, %.1f) a %.0f m del sitio mas cercano (ISD de la zona %.0f m)" % (sig_id, k, x, y, d_i, isd_k))
        sig_id += 1
        xy = np.vstack([xy, [x, y]])
        dmin = np.minimum(dmin, np.hypot(px[:, 0] - x, px[:, 1] - y))
    print("  Z%d | %8d | %5d | %9d | %7d" % (k, obj[k], antes, falta, antes + falta))

if not nuevos:
    print("\nNo hay deficit: no se cambia nada.")
    sys.exit(0)
out = pd.concat([g, gpd.GeoDataFrame(nuevos, geometry="geometry", crs=g.crs)], ignore_index=True)
tot = int((out["zona"] > 0).sum())
print("\nTotal en la zona de diseno: %d (Excel: %d)" % (tot, sum(obj.values())))
if abs(tot - sum(obj.values())) != 0:
    print("AVISO: el total no coincide con el Excel.")
pre = os.path.join(D, "sitios_%s_ajustado_pre19b.gpkg" % TECH)
if not os.path.exists(pre):
    shutil.copy2(src, pre)
    print("Copia previa:", pre)
os.remove(src)
out.to_file(src, layer="sitios", driver="GPKG")
if elim is not None and len(elim):
    elim.to_file(src, layer="eliminados", driver="GPKG")
out.drop(columns="geometry").to_csv(os.path.join(D, "sitios_%s_ajustado.csv" % TECH), index=False)
print("Guardado:", src, "y el CSV")
