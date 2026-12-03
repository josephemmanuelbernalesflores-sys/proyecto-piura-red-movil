import json
import numpy as np
import rasterio
import geopandas as gpd
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from rasterio.features import rasterize
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

ruta_urb = _os.path.join(_DATOS, "zona_urbana_piura.gpkg")
ruta_wc = _os.path.join(_DATOS, "worldcover_piura_utm.tif")
ruta_json = _os.path.join(_DATOS, "malla_calculo.json")

with open(ruta_json) as f:
    m = json.load(f)
transform = from_origin(m["x0"], m["y1"], m["px"], m["px"])
alto, ancho = m["alto"], m["ancho"]

# 1) Clutter a la malla (clase dominante)
with rasterio.open(ruta_wc) as src:
    print("WorldCover origen: CRS", src.crs, "| píxel", src.res, "| nodata", src.nodata)
    clutter = np.zeros((alto, ancho), dtype="uint8")
    reproject(
        source=rasterio.band(src, 1),
        destination=clutter,
        src_transform=src.transform,
        src_crs=src.crs,
        src_nodata=0,
        dst_transform=transform,
        dst_crs="EPSG:32717",
        dst_nodata=0,
        resampling=Resampling.mode,
    )

# 2) Máscaras de diseño y cálculo
calc = gpd.read_file(ruta_urb, layer="calculo_2km")
dis = gpd.read_file(ruta_urb, layer="urbana_diseno")
mask_calc = rasterize(calc.geometry, out_shape=(alto, ancho), transform=transform, fill=0, default_value=1, dtype="uint8")
mask_dis = rasterize(dis.geometry, out_shape=(alto, ancho), transform=transform, fill=0, default_value=1, dtype="uint8")

px_km2 = (m["px"] / 1000.0) ** 2
print("\nÁrea por máscara (conteo de píxeles):")
print("  Cálculo: %.1f km² (vector: %.1f)" % (mask_calc.sum() * px_km2, calc.geometry.area.sum() / 1e6))
print("  Diseño:  %.1f km² (vector: %.1f)" % (mask_dis.sum() * px_km2, dis.geometry.area.sum() / 1e6))

# 3) Composición de clases
nombres = {0: "SIN DATO", 10: "Arbolado", 20: "Arbustos", 30: "Pastizal", 40: "Cultivo",
           50: "Construido", 60: "Árido", 80: "Agua", 90: "Humedal"}
def reporte(titulo, mask):
    print("\n" + titulo)
    vals, cuentas = np.unique(clutter[mask == 1], return_counts=True)
    total = cuentas.sum()
    for v, c in zip(vals, cuentas):
        print("  %3d %-11s %7.1f km²  %5.1f %%" % (v, nombres.get(int(v), "?"), c * px_km2, 100 * c / total))
reporte("Clutter en zona de DISEÑO:", mask_dis)
reporte("Clutter en zona de CÁLCULO:", mask_calc)

# 4) Guardar
def guardar(ruta, arr, dtype):
    with rasterio.open(ruta, "w", driver="GTiff", height=alto, width=ancho, count=1, dtype=dtype,
                       crs="EPSG:32717", transform=transform, nodata=0, compress="deflate") as dst:
        dst.write(arr.astype(dtype), 1)
    print("Guardado:", ruta)

guardar(_os.path.join(_DATOS, "clutter_utm25.tif"), clutter, "uint8")
guardar(_os.path.join(_DATOS, "mascara_diseno_25.tif"), mask_dis, "uint8")
guardar(_os.path.join(_DATOS, "mascara_calculo_25.tif"), mask_calc, "uint8")