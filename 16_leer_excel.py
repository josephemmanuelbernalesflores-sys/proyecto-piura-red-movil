import glob
import json
import numpy as np
import openpyxl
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

# ---- Criterios (SUPUESTOS del grupo, ajustables) ----
WIN = 21     # ventana de densidad en píxeles (21 x 25 m = 525 m)
T1 = 0.75    # Z1 núcleo denso: fracción construida en la ventana >= T1
T3 = 0.35    # Z3 periurbano: fracción construida en la ventana < T3
MIN_Z1_KM2 = 1.0  # se descartan manchas de Z1 menores a esto

# ---- 1) Leer el Excel (solo lectura) ----
archivos = sorted(glob.glob(_os.path.join(_BASE, "Planificacion_LinkBudget*.xlsx")))
print("Excel encontrados:", archivos)
if archivos:
    ruta_x = [a for a in archivos if "v2" in a.lower()] or archivos
    ruta_x = ruta_x[-1]
    wb = openpyxl.load_workbook(ruta_x, data_only=True)
    print("Usando:", ruta_x)
    print("Nº de hojas:", len(wb.sheetnames))
    print("Entradas!B16 (escenario):", wb["Entradas"]["B16"].value)
    if "Zonas" in wb.sheetnames:
        z = wb["Zonas"]
        for r in (5, 6, 7):
            print("  Zonas fila %d: %s | %% área actual = %s | escenario = %s" % (r, z.cell(r, 1).value, z.cell(r, 3).value, z.cell(r, 5).value))
    else:
        print("¡Este Excel NO tiene hoja Zonas (no es el v2)!")

# ---- 2) Leer clutter y máscara de diseño ----
with rasterio.open(D + r"\clutter_utm25.tif") as s:
    clutter = s.read(1)
    transform = s.transform
with rasterio.open(D + r"\mascara_diseno_25.tif") as s:
    dis = s.read(1) == 1

# ---- 3) Densidad de construido en ventana móvil ----
construido = (clutter == 50).astype("float32")
frac = ndi.uniform_filter(construido, size=WIN, mode="nearest")
area_dis = dis.sum() * PIX_KM2
print("\nZona de diseño: %.1f km²" % area_dis)

print("\nSensibilidad (fracción construida en ventana de %d m):" % (WIN * PX))
for t in (0.65, 0.70, 0.75, 0.80, 0.85):
    a = ((frac >= t) & dis).sum() * PIX_KM2
    print("  >= %.2f : %5.1f km² (%4.1f %% del diseño)  <- candidato Z1" % (t, a, 100 * a / area_dis))
for t in (0.25, 0.35, 0.45, 0.55):
    a = ((frac < t) & dis).sum() * PIX_KM2
    print("  <  %.2f : %5.1f km² (%4.1f %% del diseño)  <- candidato Z3" % (t, a, 100 * a / area_dis))

# ---- 4) Zonas con los umbrales por defecto ----
z1 = (frac >= T1) & dis
lab, n = ndi.label(z1, structure=np.ones((3, 3)))
if n > 0:
    tam = ndi.sum(z1, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, t in enumerate(tam) if t * PIX_KM2 >= MIN_Z1_KM2])
else:
    keep = np.zeros_like(z1)
z1 = keep
z3 = (frac < T3) & dis & ~z1
z2 = dis & ~z1 & ~z3

zona = np.zeros(clutter.shape, dtype="uint8")
zona[z1] = 1
zona[z2] = 2
zona[z3] = 3
zs = ndi.median_filter(zona, size=7)  # limpia píxeles sueltos
zs[~dis] = 0
zs[dis & (zs == 0)] = zona[dis & (zs == 0)]

print("\nZonas finales (T1=%.2f, T3=%.2f, ventana %d m):" % (T1, T3, WIN * PX))
nombres = {1: "Z1 núcleo denso", 2: "Z2 consolidado", 3: "Z3 periurbano"}
for k in (1, 2, 3):
    a = (zs == k).sum() * PIX_KM2
    print("  %-16s %5.1f km²  %5.1f %%" % (nombres[k], a, 100 * a / area_dis))
print("  Suma: %.1f km²" % ((zs > 0).sum() * PIX_KM2))

# ---- 5) Guardar raster y vector ----
with rasterio.open(D + r"\zonas_25.tif", "w", driver="GTiff", height=zs.shape[0], width=zs.shape[1],
                   count=1, dtype="uint8", crs="EPSG:32717", transform=transform, nodata=0, compress="deflate") as dst:
    dst.write(zs, 1)
geoms = [{"zona": int(v), "geometry": shape(g)} for g, v in shapes(zs, mask=zs > 0, transform=transform)]
gdf = gpd.GeoDataFrame(geoms, crs="EPSG:32717").dissolve(by="zona").reset_index()
gdf.to_file(D + r"\zonas_Z.gpkg", layer="zonas_Z1Z2Z3", driver="GPKG")
print("\nGuardado: zonas_25.tif y zonas_Z.gpkg (capa zonas_Z1Z2Z3)")