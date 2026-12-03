import os, shutil, sys
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.transform import xy, rowcol
from shapely.geometry import Point
from pyproj import Transformer
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 3:
    sys.exit("Uso: python 21_mover_sitios_agua.py LTE|NR id1 id2 ...")
TECH = sys.argv[1].upper()
IDS = [int(a) for a in sys.argv[2:]]
D = _DATOS
GPKG = os.path.join(D, "sitios_%s_ajustado.gpkg" % TECH)
CSV = os.path.join(D, "sitios_%s_ajustado.csv" % TECH)
TIF = os.path.join(D, "clutter_utm25.tif")
RADIO_M = 400

resp = GPKG.replace(".gpkg", "_respaldo.gpkg")
if not os.path.exists(resp):
    shutil.copy2(GPKG, resp)

s = gpd.read_file(GPKG, layer="sitios")
with rasterio.open(TIF) as src:
    arr = src.read(1)
    T = src.transform
tr = Transformer.from_crs(32717, 4326, always_xy=True)

for ID in IDS:
    fila = s.index[s["id"] == ID]
    if len(fila) != 1:
        sys.exit("No encontre un unico sitio con id %d" % ID)
    i = fila[0]
    x0, y0 = float(s.loc[i, "x_utm"]), float(s.loc[i, "y_utm"])
    r0, c0 = rowcol(T, x0, y0)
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
        print("Sitio %d: no hay pixel valido dentro de %d m, NO se movio" % (ID, RADIO_M))
        continue
    k = np.where(ok)[0][np.argmin(d[ok])]
    x1, y1 = round(float(xs[k]), 1), round(float(ys[k]), 1)
    otros = s.drop(index=i)
    dmin = np.hypot(otros["x_utm"] - x1, otros["y_utm"] - y1).min()
    lon, lat = tr.transform(x1, y1)
    s.loc[i, "x_utm"], s.loc[i, "y_utm"] = x1, y1
    s.loc[i, "lon"], s.loc[i, "lat"] = round(lon, 6), round(lat, 6)
    s.at[i, "geometry"] = Point(x1, y1)
    print("Sitio %d movido %.0f m: (%.1f, %.1f) -> (%.1f, %.1f) | clase nueva %d | vecino mas cercano %.0f m"
          % (ID, d[k], x0, y0, x1, y1, int(cl[k]), dmin))

s.to_file(GPKG, layer="sitios", driver="GPKG")
s.drop(columns="geometry").to_csv(CSV, index=False)
print("Guardado:", GPKG)