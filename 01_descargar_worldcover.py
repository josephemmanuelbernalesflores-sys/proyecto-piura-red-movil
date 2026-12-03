from pathlib import Path
import numpy as np
import rasterio
from rasterio.windows import from_bounds
import geopandas as gpd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = Path(_BASE)
OUT = BASE / "datos"
OUT.mkdir(exist_ok=True)

# Tile S06W081 de ESA WorldCover 2021 v200 (supuesto: cubre lat -6 a -3, lon -81 a -78)
URL = ("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/"
       "v200/2021/map/ESA_WorldCover_10m_2021_v200_S06W081_Map.tif")

# 1) Límite de Piura (pasado a lat/lon, que es el sistema del raster)
zona = gpd.read_file(BASE / "zona_piura_admin.gpkg").to_crs(4326)
minx, miny, maxx, maxy = zona.total_bounds
margen = 0.02  # ~2 km extra por lado
minx, miny, maxx, maxy = minx - margen, miny - margen, maxx + margen, maxy + margen
print("Ventana lon/lat:", round(minx, 4), round(miny, 4), round(maxx, 4), round(maxy, 4))

# 2) Leer solo esa ventana del archivo remoto (no se descarga todo el tile)
with rasterio.open(URL) as src:
    print("CRS del raster:", src.crs)
    win = from_bounds(minx, miny, maxx, maxy, src.transform)
    data = src.read(1, window=win)
    transform = src.window_transform(win)
    profile = src.profile.copy()

for k in ("blockxsize", "blockysize", "tiled"):
    profile.pop(k, None)
profile.update(driver="GTiff", height=data.shape[0], width=data.shape[1],
               transform=transform, compress="lzw")

# 3) Guardar
with rasterio.open(OUT / "worldcover_piura.tif", "w", **profile) as dst:
    dst.write(data, 1)

# 4) Resumen
clases, cuentas = np.unique(data, return_counts=True)
print("Tamaño de la imagen:", data.shape)
for c, n in zip(clases, cuentas):
    print(f"Clase {c}: {n} píxeles")
km2_pixel = 0.0000854  # ~9.2 m x 9.3 m a esta latitud (aproximado)
if 50 in clases:
    print("Área construida (clase 50), aprox. en km²:",
          round(cuentas[clases == 50].sum() * km2_pixel, 1))
else:
    print("no aparece la clase 50")