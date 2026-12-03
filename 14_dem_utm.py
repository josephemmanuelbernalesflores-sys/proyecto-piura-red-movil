import json
import math
import numpy as np
import rasterio
import geopandas as gpd
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

PX = 25.0  # tamaño de píxel de cálculo (m), SUPUESTO
ruta_urb = _os.path.join(_DATOS, "zona_urbana_piura.gpkg")
ruta_dem = _os.path.join(_DATOS, "Copernicus_DSM_COG_10_S06_00_W081_00_DEM.tif")
ruta_out = _os.path.join(_DATOS, "dem_calculo_utm25.tif")
ruta_json = _os.path.join(_DATOS, "malla_calculo.json")

calc = gpd.read_file(ruta_urb, layer="calculo_2km")
print("CRS calculo:", calc.crs)
minx, miny, maxx, maxy = calc.total_bounds

# Alinear esquinas a múltiplos de PX
x0 = math.floor(minx / PX) * PX
y1 = math.ceil(maxy / PX) * PX
ancho = math.ceil((maxx - x0) / PX)
alto = math.ceil((y1 - miny) / PX)
transform = from_origin(x0, y1, PX, PX)
print("Malla: %d columnas x %d filas = %.2f millones de píxeles" % (ancho, alto, ancho * alto / 1e6))
print("Esquina superior izquierda UTM: %.0f, %.0f" % (x0, y1))

with rasterio.open(ruta_dem) as src:
    print("DEM origen: CRS", src.crs, "| tamaño", src.width, "x", src.height, "| nodata", src.nodata)
    destino = np.full((alto, ancho), -9999, dtype="float32")
    reproject(
        source=rasterio.band(src, 1),
        destination=destino,
        src_transform=src.transform,
        src_crs=src.crs,
        src_nodata=src.nodata,
        dst_transform=transform,
        dst_crs="EPSG:32717",
        dst_nodata=-9999,
        resampling=Resampling.bilinear,
    )

validos = destino[destino != -9999]
print("Píxeles válidos: %.1f %%" % (100 * validos.size / destino.size))
print("Elevación mín / media / máx: %.1f / %.1f / %.1f m" % (validos.min(), validos.mean(), validos.max()))

with rasterio.open(
    ruta_out, "w", driver="GTiff", height=alto, width=ancho, count=1,
    dtype="float32", crs="EPSG:32717", transform=transform, nodata=-9999, compress="deflate",
) as dst:
    dst.write(destino, 1)

with open(ruta_json, "w") as f:
    json.dump({"px": PX, "x0": x0, "y1": y1, "ancho": ancho, "alto": alto, "crs": "EPSG:32717"}, f)
print("Guardado:", ruta_out)
print("Guardado:", ruta_json)