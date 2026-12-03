"""38_reserva_robustez.py LTE|NR N
Densificacion local: agrega N sitios de RESERVA (origen = 'reserva') donde la cobertura es mas debil bajo un escenario
de estres. Sirve para que la cobertura de area siga >= 95 % en los casos de sensibilidad (sigma 10 dB, potencia -3 dB).

Metodo (aproximado; el resultado real se mide despues con la simulacion completa):
  1. Toma el RSRP del diseno optimizado (rsrp_<TECH>.tif) y calcula la probabilidad de cobertura por pixel en el
     escenario de estres: potencia -3 dB y sigma 10 dB (en Z1, sigma 10 combinada con 4.4 dB de O2I).
  2. Suaviza el deficit (1 - probabilidad) en una ventana de ~1 km y coloca un sitio en el maximo.
  3. Supone resuelta la zona alrededor del sitio (radio R_CUBRE) y repite hasta colocar N sitios.
Condiciones de cada sitio: pixel valido (sin agua, humedal ni fuera de zona), dentro de la zona de diseno y a una
distancia de cualquier sitio existente >= 0.5 x ISD de su zona (la misma regla del paso 19).
Hace copia de sitios_<TECH>_ajustado.gpkg (sitios_<TECH>_ajustado_pre38.gpkg) y del RSRP (rsrp_<TECH>_pre38.tif);
si se corre otra vez con otro N, parte de esas copias. Despues: 22, 27 y 23-26 (ver README).
"""
import os, sys, shutil
import numpy as np
import geopandas as gpd
import pandas as pd
import rasterio
from pyproj import Transformer
from scipy.ndimage import uniform_filter
from scipy.special import ndtr
from scipy.spatial import cKDTree
from shapely.geometry import Point

if len(sys.argv) < 3:
    sys.exit("Uso: python 38_reserva_robustez.py LTE|NR N")
TECH = sys.argv[1].upper()
N = int(sys.argv[2])
AQUI = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get("PIURA_DATOS", os.path.join(os.environ.get("PIURA_BASE", AQUI), "datos"))
UMBRAL, DESV_POT, SIG_CIUDAD, SIG_O2I = -105.0, 3.0, 10.0, 4.4
R_CUBE, VENT = 500.0, 1000.0                    # m: radio que se da por resuelto, ventana de suavizado
NO_VALIDO = {0, 80, 90}

gp = os.path.join(D, "sitios_%s_ajustado.gpkg" % TECH)
gp0 = gp.replace(".gpkg", "_pre38.gpkg")
rs_f = os.path.join(D, "rsrp_%s.tif" % TECH)
rs0 = rs_f.replace(".tif", "_pre38.tif")
if not os.path.exists(gp0):
    shutil.copy2(gp, gp0)
if not os.path.exists(rs0):
    shutil.copy2(rs_f, rs0)
g = gpd.read_file(gp0, layer="sitios").reset_index(drop=True)
try:
    elim = gpd.read_file(gp0, layer="eliminados")
except Exception:
    elim = None
if "origen" not in g.columns:
    g["origen"] = "malla"

def leer(nombre):
    with rasterio.open(os.path.join(D, nombre)) as s:
        return s.read(1), s.transform, s.nodata
rsrp, T, nod = leer(os.path.basename(rs0))
zon = leer("zonas_auto_25.tif")[0]
msk = leer("mascara_diseno_25.tif")[0] > 0
cl = leer("clutter_utm25.tif")[0]
H, W = rsrp.shape
rsrp = np.where((rsrp == nod) | ~np.isfinite(rsrp), -200.0, rsrp).astype(np.float64)
xs = T.c + (np.arange(W) + 0.5) * T.a
ys = T.f + (np.arange(H) + 0.5) * T.e
sig = np.where(zon == 1, np.hypot(SIG_CIUDAD, SIG_O2I), SIG_CIUDAD)
p_est = ndtr((rsrp - DESV_POT - UMBRAL) / sig)
print("Tecnologia %s | cobertura de area aproximada en el escenario de estres (potencia -%g dB, sigma %g dB): %.2f %%"
      % (TECH, DESV_POT, SIG_CIUDAD, 100 * p_est[msk].mean()))
deficit = np.where(msk, 1.0 - p_est, 0.0)
valido = msk & ~np.isin(cl, list(NO_VALIDO))
isd_z = {z: float(g.loc[g["zona"] == z, "isd_m"].median()) for z in (1, 2, 3)}
altura = float(g["altura_m"].iloc[0])
pix = abs(T.a)
vent = max(int(VENT / pix) | 1, 3)
xy = np.column_stack([g["x_utm"], g["y_utm"]]).astype(float)
tr = Transformer.from_crs(32717, 4326, always_xy=True)
nuevos, sig_id = [], int(g["id"].max()) + 1
print("\nSitios de reserva (id | zona | X, Y | deficit local | dist. al vecino)")
for _ in range(N):
    suav = uniform_filter(deficit, size=vent, mode="constant")
    dmin = cKDTree(xy).query(np.column_stack([xs[None, :].repeat(H, 0).ravel(), ys[:, None].repeat(W, 1).ravel()]))[0].reshape(H, W)
    regla = np.zeros((H, W), bool)
    for z in (1, 2, 3):
        regla |= (zon == z) & (dmin >= 0.5 * isd_z[z])
    cand = np.where(valido & regla, suav, -1.0)
    if cand.max() <= 0:
        print("No quedan pixeles candidatos; se detiene con %d sitios." % len(nuevos)); break
    r, c = np.unravel_index(int(np.argmax(cand)), cand.shape)
    x, y = round(float(xs[c]), 1), round(float(ys[r]), 1)
    z = int(zon[r, c])
    lon, lat = tr.transform(x, y)
    nuevos.append(dict(id=sig_id, zona=z, isd_m=round(isd_z[z], 1), altura_m=altura, x_utm=x, y_utm=y, cerca=0,
                       lon=round(lon, 6), lat=round(lat, 6), origen="reserva", geometry=Point(x, y)))
    print("  %d | Z%d | %.1f, %.1f | %.2f | %.0f m" % (sig_id, z, x, y, suav[r, c], dmin[r, c]))
    sig_id += 1
    xy = np.vstack([xy, [x, y]])
    rr, cc = np.ogrid[:H, :W]
    deficit[((rr - r) ** 2 + (cc - c) ** 2) * pix ** 2 <= R_CUBE ** 2] = 0.0
if not nuevos:
    sys.exit("No se agrego ningun sitio.")
out = pd.concat([g, gpd.GeoDataFrame(nuevos, geometry="geometry", crs=g.crs)], ignore_index=True)
print("\nSitios en la zona de diseno: %d -> %d" % (int((g["zona"] > 0).sum()), int((out["zona"] > 0).sum())))
os.remove(gp)
out.to_file(gp, layer="sitios", driver="GPKG")
if elim is not None and len(elim):
    elim.to_file(gp, layer="eliminados", driver="GPKG")
out.drop(columns="geometry").to_csv(os.path.join(D, "sitios_%s_ajustado.csv" % TECH), index=False)
print("Guardado:", gp)
print("Ahora corre: 22_azimut_tilt.py, 27_optimizar.py y run_all.py --sim --informes (borra antes sectores_%s_base.csv)." % TECH)
