"""Paso 19: resuelve sitios demasiado cercanos entre zonas de distinto ISD.
Regla (la misma de la columna `cerca` del script 18): un sitio es 'cercano' si tiene un vecino a
menos de FACTOR x su propio ISD local. Prioridad: gana el sitio de la zona MAS DENSA (menor ISD);
el sitio de la zona mas dispersa que queda demasiado cerca se elimina.
NO modifica el archivo original: escribe sitios_<TECH>_ajustado.gpkg (capas `sitios` y `eliminados`).
Uso:  python .\\19_resolver_cercanos.py LTE        (opcional: un segundo argumento con FACTOR, por defecto 0.5)
"""
import os, sys
import numpy as np
import geopandas as gpd
from scipy.spatial import cKDTree
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = os.environ.get("PIURA_BASE", _BASE)
D = os.path.join(BASE, "datos")
TECH = (sys.argv[1] if len(sys.argv) > 1 else "LTE").upper()
FACTOR = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
if TECH not in ("LTE", "NR"):
    sys.exit("Uso: python 19_resolver_cercanos.py LTE   (o NR)")

src = os.path.join(D, f"sitios_{TECH}.gpkg")
g = gpd.read_file(src, layer="sitios").reset_index(drop=True)
for col in ("zona", "isd_m"):
    if col not in g.columns:
        sys.exit(f"Falta la columna '{col}' en {src}")
xy = np.column_stack([g.geometry.x.values, g.geometry.y.values])
isd = g["isd_m"].astype(float).values
zona = g["zona"].astype(int).values

# --- orden de prioridad: menor ISD primero (zona mas densa gana); a igualdad, orden original
orden = np.lexsort((np.arange(len(g)), isd))
aceptados = []          # indices aceptados
eliminado = np.zeros(len(g), dtype=bool)
pts_acc = np.empty((0, 2))
tree = None
for k, i in enumerate(orden):
    if len(aceptados):
        # distancia al aceptado mas cercano (recalculo simple; n es pequeno)
        d = np.min(np.hypot(pts_acc[:, 0] - xy[i, 0], pts_acc[:, 1] - xy[i, 1]))
        if d < FACTOR * isd[i]:
            eliminado[i] = True
            continue
    aceptados.append(i)
    pts_acc = np.vstack([pts_acc, xy[i]])

ok = g[~eliminado].copy()
quitados = g[eliminado].copy()

# --- verificacion posterior: ningun sitio aceptado debe quedar 'cercano'
t = cKDTree(np.column_stack([ok.geometry.x, ok.geometry.y]))
dd, _ = t.query(np.column_stack([ok.geometry.x, ok.geometry.y]), k=2)
ok["cerca"] = (dd[:, 1] < FACTOR * ok["isd_m"].astype(float).values).astype(int)
print(f"Tecnologia: {TECH} | FACTOR = {FACTOR}")
print(f"Sitios antes: {len(g)} | eliminados: {len(quitados)} | despues: {len(ok)}")
print(f"Distancia minima entre vecinos DESPUES: {dd[:,1].min():.0f} m | sitios aun 'cerca': {int(ok['cerca'].sum())}")
print()
print("Zona | antes | eliminados | despues")
for z in sorted(set(zona)):
    a = int((g['zona'] == z).sum()); e = int((quitados['zona'] == z).sum())
    print(f"  {z}  | {a:5d} | {e:10d} | {a-e:7d}")
dis_antes = int((g['zona'] > 0).sum()); dis_desp = int((ok['zona'] > 0).sum())
print(f"En la zona de DISENO (zonas 1-3): antes {dis_antes} -> despues {dis_desp} (diferencia {dis_desp-dis_antes}, {100*(dis_desp-dis_antes)/dis_antes:+.1f} %)")

out = os.path.join(D, f"sitios_{TECH}_ajustado.gpkg")
if os.path.exists(out):
    os.remove(out)
ok.to_file(out, layer="sitios", driver="GPKG")
quitados.to_file(out, layer="eliminados", driver="GPKG")
ok.drop(columns="geometry").to_csv(os.path.join(D, f"sitios_{TECH}_ajustado.csv"), index=False)
print("\nGuardado:", out, "(capas `sitios` y `eliminados`) y el CSV")
