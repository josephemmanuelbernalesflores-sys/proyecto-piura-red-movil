import os
import sys
import glob
import numpy as np
import shapely
import geopandas as gpd
import openpyxl
from scipy.spatial import cKDTree
from shapely.geometry import Point
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BASE = _BASE
D = os.path.join(BASE, "datos")
TECH = (sys.argv[1] if len(sys.argv) > 1 else "LTE").upper()
if TECH not in ("LTE", "NR"):
    sys.exit("Uso: python 18_malla_sitios.py LTE   (o NR)")

COL_N = {"LTE": "J", "NR": "N"}[TECH]       # sitios finales por zona (hoja Zonas)
COL_H = {"LTE": "B", "NR": "C"}[TECH]       # altura de antena (hoja Entradas, fila 36)


def unir(gdf):
    try:
        return gdf.geometry.union_all()
    except AttributeError:
        return gdf.geometry.unary_union


def red_triangular(poly, isd, ox, oy, origen):
    """Retícula triangular (filas E-O) anclada a un origen común, para que las zonas encajen entre sí."""
    x0, y0 = origen
    minx, miny, maxx, maxy = poly.bounds
    dy = isd * np.sqrt(3) / 2.0
    j0 = int(np.floor((miny - y0) / dy)) - 2
    j1 = int(np.ceil((maxy - y0) / dy)) + 2
    xs, ys = [], []
    for j in range(j0, j1 + 1):
        xb = x0 + ox * isd + (j % 2) * isd / 2.0
        i0 = int(np.floor((minx - xb) / isd)) - 1
        i1 = int(np.ceil((maxx - xb) / isd)) + 1
        x = xb + np.arange(i0, i1 + 1) * isd
        xs.append(x)
        ys.append(np.full_like(x, y0 + oy * dy + j * dy))
    xs, ys = np.concatenate(xs), np.concatenate(ys)
    ok = shapely.contains_xy(poly, xs, ys)
    return xs[ok], ys[ok]


def ajustar(poly, n_obj, area_km2, origen, escalas=np.linspace(0.85, 1.20, 36), offs=np.linspace(0, 1, 5)):
    isd0 = np.sqrt(area_km2 * 1e6 / (n_obj * np.sqrt(3) / 2.0))
    mejor = None
    for s in escalas:
        for ox in offs:
            for oy in offs:
                x, y = red_triangular(poly, isd0 * s, ox, oy, origen)
                clave = (abs(len(x) - n_obj), abs(s - 1.0))
                if mejor is None or clave < mejor[0]:
                    mejor = (clave, isd0 * s, ox, oy, x, y)
    _, isd, ox, oy, x, y = mejor
    return isd0, isd, ox, oy, x, y


# ---- 1) Objetivos desde el Excel v3 (solo lectura) ----
cand = sorted(glob.glob(os.path.join(BASE, "Planificacion_LinkBudget*v3*.xlsx")))
if not cand:
    sys.exit("No encuentro el Excel v3 en " + BASE)
wb = openpyxl.load_workbook(cand[-1], data_only=True)
print("Excel:", cand[-1], "| tecnología:", TECH)
if wb["Entradas"]["B16"].value != "Mixto por zonas":
    print("AVISO: Entradas!B16 =", wb["Entradas"]["B16"].value, "(se esperaba 'Mixto por zonas')")
zx = wb["Zonas"]
obj = {}
for k, r in ((1, 5), (2, 6), (3, 7)):
    area, n = zx["F%d" % r].value, zx["%s%d" % (COL_N, r)].value
    if area is None or n is None:
        sys.exit("El Excel no tiene valores guardados: ábrelo, pulsa Ctrl+S y repite.")
    obj[k] = (float(area), int(n))
altura = wb["Entradas"]["%s36" % COL_H].value
print("Objetivos (área km², sitios):", obj, "| altura antena:", altura, "m")

# ---- 2) Zonas del SIG ----
zonas = gpd.read_file(os.path.join(D, "zonas_auto.gpkg"), layer="zonas_auto")
poly = {k: unir(zonas[zonas["zona"] == k]) for k in (1, 2, 3)}
dis = unir(gpd.read_file(os.path.join(D, "zona_urbana_piura.gpkg"), layer="urbana_diseno"))
calc = unir(gpd.read_file(os.path.join(D, "zona_urbana_piura.gpkg"), layer="calculo_2km"))
anillo = calc.difference(dis)
origen = (calc.bounds[0], calc.bounds[1])

# ---- 3) Malla por zona ----
filas = []
isd_z = {}
print("\nZona | objetivo | logrado | ISD inicial -> ajustado (m)")
for k in (1, 2, 3):
    a, n = obj[k]
    isd0, isd, ox, oy, x, y = ajustar(poly[k], n, a, origen)
    isd_z[k] = (isd, ox, oy)
    print("  Z%d | %6d | %6d | %5.0f -> %5.0f" % (k, n, len(x), isd0, isd))
    filas += [(k, xi, yi, isd) for xi, yi in zip(x, y)]

# Colchón: misma retícula que Z3 (SUPUESTO: densidad de Z3 también fuera de la zona de diseño)
isd3, ox3, oy3 = isd_z[3]
xr, yr = red_triangular(anillo, isd3, ox3, oy3, origen)
filas += [(0, xi, yi, isd3) for xi, yi in zip(xr, yr)]
print("  Colchón (zona 0): %d sitios con ISD %.0f m" % (len(xr), isd3))

# ---- 4) Chequeo de cercanía ----
arr = np.array([(f[1], f[2]) for f in filas])
isd_loc = np.array([f[3] for f in filas])
dist, _ = cKDTree(arr).query(arr, k=2)
nn = dist[:, 1]
cerca = nn < 0.5 * isd_loc
print("\nDistancia mínima al vecino más cercano: %.0f m" % nn.min())
print("Sitios con vecino a menos de 0.5·ISD local: %d de %d" % (cerca.sum(), len(arr)))

tot_obj = sum(n for _, n in obj.values())
tot_log = sum(1 for f in filas if f[0] > 0)
print("Total en zona de diseño: %d (Excel: %d) | Total con colchón: %d" % (tot_log, tot_obj, len(filas)))

# ---- 5) Guardar ----
gdf = gpd.GeoDataFrame(
    {"id": range(1, len(filas) + 1), "zona": [f[0] for f in filas], "isd_m": [round(f[3], 1) for f in filas],
     "altura_m": altura, "x_utm": arr[:, 0].round(1), "y_utm": arr[:, 1].round(1), "cerca": cerca},
    geometry=[Point(a, b) for a, b in arr], crs="EPSG:32717")
ll = gdf.to_crs(4326)
gdf["lon"], gdf["lat"] = ll.geometry.x.round(6), ll.geometry.y.round(6)
salida = os.path.join(D, "sitios_%s.gpkg" % TECH)
gdf.to_file(salida, layer="sitios", driver="GPKG")
gdf.drop(columns="geometry").to_csv(os.path.join(D, "sitios_%s.csv" % TECH), index=False)
print("\nGuardado:", salida, "(capa sitios) y el CSV")
