import os, shutil, sys
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import xy
from shapely.geometry import Point
from pyproj import Transformer

D = r"E:\proyecto_piura\datos"
GPKG = os.path.join(D, "sitios_LTE_ajustado.gpkg")
CSV = os.path.join(D, "sitios_LTE_ajustado.csv")
TIF = os.path.join(D, "clutter_utm25.tif")
ID = 248
RADIO_M = 400

shutil.copy2(GPKG, GPKG.replace(".gpkg", "_respaldo.gpkg"))
s = gpd.read_file(GPKG, layer="sitios")
fila = s.index[s["id"] == ID]
if len(fila) != 1:
    sys.exit("No encontre un unico sitio con id %d" % ID)
i = fila[0]
x0, y0 = float(s.loc[i, "x_utm"]), float(s.loc[i, "y_utm"])

with rasterio.open(TIF) as src:
    arr = src.read(1)
    T = src.transform
    r0, c0 = src.index(x0, y0)
    n = int(RADIO_M / abs(T.a))
    rr, cc = np.mgrid[max(r0 - n, 0):min(r0 + n + 1, arr.shape[0]),
                      max(c0 - n, 0):min(c0 + n + 1, arr.shape[1])]
    rr, cc = rr.ravel(), cc.ravel()
    xs, ys = xy(T, rr, cc)
    xs, ys = np.array(xs), np.array(ys)
    cl = arr[rr, cc]

d = np.hypot(xs - x0, ys - y0)
ok = (~np.isin(cl, [0, 80, 90])) & (d <= RADIO_M)
if not ok.any():
    sys.exit("No hay pixel valido dentro de %d m" % RADIO_M)
k = np.where(ok)[0][np.argmin(d[ok])]
x1, y1 = round(float(xs[k]), 1), round(float(ys[k]), 1)

otros = s.drop(index=i)
dmin = np.hypot(otros["x_utm"] - x1, otros["y_utm"] - y1).min()

lon, lat = Transformer.from_crs(32717, 4326, always_xy=True).transform(x1, y1)
s.loc[i, "x_utm"], s.loc[i, "y_utm"] = x1, y1
s.loc[i, "lon"], s.loc[i, "lat"] = round(lon, 6), round(lat, 6)
s.at[i, "geometry"] = Point(x1, y1)

s.to_file(GPKG, layer="sitios", driver="GPKG")
s.drop(columns="geometry").to_csv(CSV, index=False)

print("Sitio %d movido %.0f m: (%.1f, %.1f) -> (%.1f, %.1f)" % (ID, d[k], x0, y0, x1, y1))
print("Clase WorldCover en la nueva posicion:", int(cl[k]))
print("Distancia al sitio vecino mas cercano: %.0f m" % dmin)