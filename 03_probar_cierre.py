from pathlib import Path
import numpy as np
import rasterio
from scipy import ndimage as ndi
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = Path(_BASE)
CLIP = BASE / "datos" / "worldcover_zona_utm.tif"
PX_KM2 = 0.0001          # 1 píxel = 10 m x 10 m = 100 m² = 0.0001 km²
MIN_ISLA_KM2 = 1.0       # manchas menores a esto se descartan (caseríos)

with rasterio.open(CLIP) as src:
    arr = src.read(1)
valid = arr != 0         # 0 = fuera de la zona
built = arr == 50        # clase 50 = construido

print("Construido bruto (km²):", round(built.sum() * PX_KM2, 1))

# distancia de cada píxel al píxel construido más cercano
dist_bg = ndi.distance_transform_edt(~built)

print("\nRadio (m) | tras cierre (km²) | sin islas <1 km² (km²) | nº manchas")
for r in (5, 10, 15, 20, 30):                    # radio en píxeles de 10 m
    dil = dist_bg <= r                           # 1) agrandar (rellena huecos)
    closed = ndi.distance_transform_edt(dil) > r  # 2) volver a achicar (cierre)
    closed |= built                              # no perder lo construido original
    closed &= valid                              # no salirse de la zona
    closed = ndi.binary_fill_holes(closed)       # tapar agujeros internos

    lab, n = ndi.label(closed, structure=np.ones((3, 3)))
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0                                 # el fondo no cuenta
    keep = sizes >= MIN_ISLA_KM2 / PX_KM2
    area_total = closed.sum() * PX_KM2
    area_final = sizes[keep].sum() * PX_KM2
    print(f"{r * 10:9d} | {area_total:17.1f} | {area_final:22.1f} | {keep.sum():10d}")