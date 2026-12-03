"""32_rasters_vista.py  -- se ejecuta en VS Code (terminal).
Recorta rsrp/sinr/rsrq/thr de LTE y NR a la ZONA DE DISENO (90 km2) y los guarda en datos\\vista\\ para mostrarlos en QGIS.
No modifica los .tif originales."""
import os
import numpy as np, rasterio
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
D = os.environ.get("PIURA_DATOS", _DATOS)
os.makedirs(os.path.join(D, "vista"), exist_ok=True)
with rasterio.open(os.path.join(D, "mascara_diseno_25.tif")) as m:
    msk = m.read(1) > 0
hechos = 0
for tech in ("LTE", "NR"):
    for var in ("rsrp", "sinr", "rsrq", "thr"):
        f = os.path.join(D, "%s_%s.tif" % (var, tech))
        if not os.path.exists(f):
            print("no existe, se omite:", f); continue
        with rasterio.open(f) as s:
            a = s.read(1); p = s.profile
        if a.shape != msk.shape:
            print("tamano distinto, se omite:", f); continue
        p.update(dtype="float32", nodata=-9999, compress="lzw")
        sal = np.where(msk & (a > -9000), a, -9999).astype("float32")
        with rasterio.open(os.path.join(D, "vista", "%s_%s.tif" % (var, tech)), "w", **p) as d:
            d.write(sal, 1)
        hechos += 1
        print("vista\\%s_%s.tif | pixeles con dato: %d de %d" % (var, tech, int((sal > -9000).sum()), int(msk.sum())))
print("Listo: %d rasters recortados a la zona de diseno." % hechos)