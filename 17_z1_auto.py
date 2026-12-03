import numpy as np
import rasterio
import geopandas as gpd
from scipy import ndimage as ndi
from rasterio.features import shapes
from shapely.geometry import shape
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

D = _DATOS
PX = 25.0
PIX_KM2 = (PX / 1000.0) ** 2

OBJ_Z1_KM2 = 9.0   # SUPUESTO: 10 % de 90 km² (hoja Zonas del Excel)
WIN_Z1 = 41        # ventana ~1 km para el núcleo
WIN_Z3 = 21        # ventana ~525 m para periurbano
T3 = 0.35          # Z3: fracción construida < T3

with rasterio.open(D + r"\clutter_utm25.tif") as s:
    clutter = s.read(1)
    transform = s.transform
with rasterio.open(D + r"\mascara_diseno_25.tif") as s:
    dis = s.read(1) == 1

constr = (clutter == 50).astype("float32")
area_dis = dis.sum() * PIX_KM2
print("Zona de diseño: %.1f km²" % area_dis)

# ---- Z1: núcleo denso de una sola pieza ----
dens = ndi.uniform_filter(constr, size=WIN_Z1, mode="nearest")
vals = dens[dis]
mejor = None
for q in np.arange(50, 99.6, 0.5):
    t = np.percentile(vals, q)
    m = (dens >= t) & dis
    lab, n = ndi.label(m, structure=np.ones((3, 3)))
    if n == 0:
        continue
    tam = ndi.sum(m, lab, range(1, n + 1))
    k = int(np.argmax(tam)) + 1
    a = tam[k - 1] * PIX_KM2
    if mejor is None or abs(a - OBJ_Z1_KM2) < mejor[0]:
        mejor = (abs(a - OBJ_Z1_KM2), t, a, lab == k)
_, t_z1, a_z1, z1 = mejor
z1 = ndi.binary_fill_holes(z1) & dis
print("Umbral de densidad Z1: %.2f | área Z1: %.1f km²" % (t_z1, z1.sum() * PIX_KM2))

rows, cols = np.nonzero(z1)
print("Z1: caja %.1f x %.1f km | centroide UTM %.0f, %.0f" % (
    (cols.max() - cols.min() + 1) * PX / 1000, (rows.max() - rows.min() + 1) * PX / 1000,
    transform.c + (cols.mean() + 0.5) * PX, transform.f - (rows.mean() + 0.5) * PX))

# ---- Z3 y Z2 fuera de Z1 ----
frac3 = ndi.uniform_filter(constr, size=WIN_Z3, mode="nearest")
z3 = (frac3 < T3) & dis & ~z1
zona = np.zeros(clutter.shape, dtype="uint8")
zona[dis] = 2
zona[z3] = 3
zona[z1] = 1
suave = ndi.median_filter(zona, size=7)
suave[~dis] = 0
suave[dis & (suave == 0)] = zona[dis & (suave == 0)]
zona = suave

print("\nZonas finales:")
nombres = {1: "Z1 núcleo denso", 2: "Z2 consolidado", 3: "Z3 periurbano"}
for k in (1, 2, 3):
    a = (zona == k).sum() * PIX_KM2
    print("  %-16s %5.1f km²  %5.1f %%   (fracción para Excel: %.3f)" % (nombres[k], a, 100 * a / area_dis, a / area_dis))
print("  Suma: %.1f km²" % ((zona > 0).sum() * PIX_KM2))

# ---- Guardar ----
with rasterio.open(D + r"\zonas_auto_25.tif", "w", driver="GTiff", height=zona.shape[0], width=zona.shape[1],
                   count=1, dtype="uint8", crs="EPSG:32717", transform=transform, nodata=0, compress="deflate") as dst:
    dst.write(zona, 1)
geoms = [{"zona": int(v), "geometry": shape(g)} for g, v in shapes(zona, mask=zona > 0, transform=transform)]
gdf = gpd.GeoDataFrame(geoms, crs="EPSG:32717").dissolve(by="zona").reset_index()
gdf.to_file(D + r"\zonas_auto.gpkg", layer="zonas_auto", driver="GPKG")
print("\nGuardado: zonas_auto_25.tif y zonas_auto.gpkg (capa zonas_auto)")