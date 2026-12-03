from pathlib import Path
import numpy as np
import rasterio
import geopandas as gpd
from rasterio.features import shapes
from scipy import ndimage as ndi
from shapely.geometry import shape
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = Path(_BASE)
CLIP = BASE / "datos" / "worldcover_zona_utm.tif"
OUT = BASE / "datos" / "mancha_urbana_candidatas.gpkg"
PX_KM2 = 0.0001          # 1 píxel = 10 m x 10 m = 0.0001 km²
MIN_ISLA_KM2 = 1.0       # manchas menores a esto se descartan (caseríos)

with rasterio.open(CLIP) as src:
    arr = src.read(1)
    transform, crs = src.transform, src.crs
valid = arr != 0         # 0 = fuera de la zona
built = arr == 50        # clase 50 = construido
dist_bg = ndi.distance_transform_edt(~built)

if OUT.exists():
    OUT.unlink()

for rm in (100, 150, 200):            # radio de cierre en metros
    r = rm // 10                      # a píxeles de 10 m

    # cierre morfológico: agrandar y volver a achicar (rellena huecos entre barrios)
    closed = ndi.distance_transform_edt(dist_bg <= r) > r
    closed |= built                   # no perder lo construido original
    closed &= valid                   # no salirse de la zona
    closed = ndi.binary_fill_holes(closed)

    # descartar manchas pequeñas (conectividad de 8 vecinos)
    lab, n = ndi.label(closed, structure=np.ones((3, 3)))
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    keep = np.isin(lab, np.where(sizes >= MIN_ISLA_KM2 / PX_KM2)[0])

    # a polígonos, con la misma conectividad (8) para que no salgan astillas
    m = keep.astype("uint8")
    geoms = [shape(g) for g, v in shapes(m, mask=m.astype(bool),
                                         transform=transform, connectivity=8)
             if v == 1]
    gdf = gpd.GeoDataFrame({"radio_m": [rm] * len(geoms)}, geometry=geoms, crs=crs)
    gdf["geometry"] = gdf.geometry.simplify(5)        # suaviza la escalerita de píxeles
    gdf["area_km2"] = (gdf.area / 1e6).round(2)
    gdf = gdf[gdf.area_km2 >= 0.5]                    # descarta astillas
    gdf = gdf.sort_values("area_km2", ascending=False).reset_index(drop=True)
    gdf["id"] = gdf.index + 1
    gdf.to_file(OUT, layer=f"cierre_{rm}m", driver="GPKG")

    print(f"\nRadio {rm} m -> total {gdf.area_km2.sum():.1f} km², {len(gdf)} manchas")
    print(gdf[["id", "area_km2"]].head(10).to_string(index=False))