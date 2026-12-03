from pathlib import Path
import numpy as np
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.mask import mask
import geopandas as gpd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = Path(_BASE)
SRC  = BASE / "datos" / "worldcover_piura.tif"
UTM  = BASE / "datos" / "worldcover_piura_utm.tif"
CLIP = BASE / "datos" / "worldcover_zona_utm.tif"
CRS_DST = "EPSG:32717"

# 1) Reproyectar a UTM 17S con píxel de 10 m (nearest = no inventa clases nuevas)
with rasterio.open(SRC) as src:
    transform, w, h = calculate_default_transform(
        src.crs, CRS_DST, src.width, src.height, *src.bounds, resolution=10)
    profile = src.profile.copy()
    profile.update(crs=CRS_DST, transform=transform, width=w, height=h,
                   nodata=0, compress="lzw")
    with rasterio.open(UTM, "w", **profile) as dst:
        reproject(source=rasterio.band(src, 1),
                  destination=rasterio.band(dst, 1),
                  resampling=Resampling.nearest)
print("Raster en UTM guardado:", UTM.name)

# 2) Recortar con el polígono de Piura (lo de afuera queda en 0 = sin dato)
zona = gpd.read_file(BASE / "zona_piura_admin.gpkg").to_crs(CRS_DST)
print("Área del polígono (km²):", round(zona.geometry.area.sum() / 1e6, 1))

with rasterio.open(UTM) as src:
    data, tr = mask(src, zona.geometry, crop=True, nodata=0)
    prof = src.profile.copy()
    prof.update(height=data.shape[1], width=data.shape[2], transform=tr)
with rasterio.open(CLIP, "w", **prof) as dst:
    dst.write(data)

# 3) Resumen: cada píxel = 100 m² = 0.0001 km²
arr = data[0]
validos = arr[arr != 0]
clases, cuentas = np.unique(validos, return_counts=True)
print("\nClase | km²    | % de la zona")
for c, n in zip(clases, cuentas):
    print(f"{c:5d} | {n * 0.0001:7.1f} | {100 * n / validos.size:5.1f} %")