"""Paso 22: revisa en que tipo de suelo (clutter WorldCover) cae cada sitio ajustado.
Marca los sitios sobre AGUA (80) o HUMEDAL (90) para revisarlos a mano en QGIS.
NO modifica nada: agrega la capa `revisar` a sitios_<TECH>_ajustado.gpkg y escribe un CSV con el conteo.
Uso:  python .\\20_revisar_sitios_clutter.py LTE        (o NR)
"""
import os, sys
import numpy as np
import geopandas as gpd
import rasterio
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = os.environ.get("PIURA_BASE", _BASE)
D = os.path.join(BASE, "datos")
TECH = (sys.argv[1] if len(sys.argv) > 1 else "LTE").upper()
if TECH not in ("LTE", "NR"):
    sys.exit("Uso: python 20_revisar_sitios_clutter.py LTE   (o NR)")

NOMBRES = {10: "arbolado", 20: "arbustos", 30: "pastizal", 40: "cultivo", 50: "construido",
           60: "arido/escasa veg.", 70: "nieve", 80: "AGUA", 90: "HUMEDAL", 95: "manglar", 100: "musgo", 0: "fuera/sin dato"}
REVISAR = {80, 90}

gpkg = os.path.join(D, f"sitios_{TECH}_ajustado.gpkg")
tif = os.path.join(D, "clutter_utm25.tif")
if not os.path.exists(gpkg):
    sys.exit(f"No encuentro {gpkg}. Corre antes 18_malla_sitios.py y 19_resolver_cercanos.py ({TECH}).")
if not os.path.exists(tif):
    tifs = [f for f in os.listdir(D) if f.lower().endswith('.tif')]
    sys.exit(f"No encuentro {tif}. Archivos .tif en datos: {tifs}")

g = gpd.read_file(gpkg, layer="sitios").reset_index(drop=True)
xy = list(zip(g.geometry.x, g.geometry.y))
with rasterio.open(tif) as src:
    if src.crs is not None and src.crs.to_epsg() not in (None, 32717):
        print("AVISO: el raster no esta en EPSG:32717 (", src.crs, ")")
    vals = np.array([int(v[0]) for v in src.sample(xy)])
    nod = src.nodata
    if nod is not None:
        vals[vals == int(nod)] = 0
g["clase"] = vals
g["nombre_clase"] = [NOMBRES.get(int(v), str(int(v))) for v in vals]

print(f"Tecnologia: {TECH} | sitios revisados: {len(g)}")
print("\nSitios por tipo de suelo y zona (0 = colchon):")
tabla = g.pivot_table(index="nombre_clase", columns="zona", values="id", aggfunc="count", fill_value=0)
tabla["total"] = tabla.sum(axis=1)
print(tabla.sort_values("total", ascending=False).to_string())

rev = g[g["clase"].isin(REVISAR)].copy()
print(f"\nSitios sobre AGUA o HUMEDAL: {len(rev)}")
for _, r in rev.iterrows():
    print(f"  id {int(r['id'])} | zona {int(r['zona'])} | {r['nombre_clase']} | X {r.geometry.x:.0f}  Y {r.geometry.y:.0f}")

# la capa `revisar` se agrega al mismo gpkg (sin tocar la capa `sitios`)
rev.to_file(gpkg, layer="revisar", driver="GPKG")
tabla.to_csv(os.path.join(D, f"sitios_{TECH}_clutter_conteo.csv"))
print("\nCapa `revisar` agregada a", gpkg, "| conteo guardado en sitios_%s_clutter_conteo.csv" % TECH)
