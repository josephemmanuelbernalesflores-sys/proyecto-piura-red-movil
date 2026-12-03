from pathlib import Path
import geopandas as gpd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = Path(_BASE)
SRC = BASE / "datos" / "mancha_urbana_candidatas.gpkg"
OUT = BASE / "datos" / "zona_urbana_piura.gpkg"
if OUT.exists():
    OUT.unlink()

def principal(layer):
    g = gpd.read_file(SRC, layer=layer)
    return g.sort_values("area_km2", ascending=False).iloc[[0]].copy()

# Zona urbana de diseño (focus): mancha principal con cierre de 200 m
z200 = principal("cierre_200m")
z200["nombre"] = "urbana_200m"
z200.to_file(OUT, layer="urbana_200m", driver="GPKG")

# Sensibilidad: cierre de 150 m
z150 = principal("cierre_150m")
z150["nombre"] = "urbana_150m_sens"
z150.to_file(OUT, layer="urbana_150m_sens", driver="GPKG")

# Zona de cálculo: urbana + 2 km de colchón, para no tener efecto de borde
# en SINR (supuesto de diseño, sin colisión con el borde del raster descargado)
calc = z200.copy()
calc["geometry"] = z200.geometry.buffer(2000)
calc["area_km2"] = (calc.area / 1e6).round(1)
calc["nombre"] = "calculo_buffer_2km"
calc.to_file(OUT, layer="calculo_buffer_2km", driver="GPKG")

# Resumen para el informe
a = z200.geometry.iloc[0]
minx, miny, maxx, maxy = a.bounds
print("Zona urbana (200 m):", round(a.area / 1e6, 1), "km²")
print("Zona 150 m (sensibilidad):", round(z150.geometry.iloc[0].area / 1e6, 1), "km²")
print("Zona de cálculo (+2 km):", float(calc.area_km2.iloc[0]), "km²")
print("Diferencia con la ficha (90 km²): %.1f %%" % ((a.area / 1e6 - 90) / 90 * 100))
print("Extensión E-O: %.1f km | N-S: %.1f km" % ((maxx - minx) / 1000, (maxy - miny) / 1000))
print("Centroide (UTM 17S): %.0f, %.0f" % (a.centroid.x, a.centroid.y))