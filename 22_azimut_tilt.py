import os, sys, math
import geopandas as gpd
from shapely.geometry import Point
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 22_azimut_tilt.py LTE|NR [ROT_grados]")
TECH = sys.argv[1].upper()
ROT = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
D = os.environ.get("PIURA_DATOS", _DATOS)
H_UE = 1.5                        # m (SUPUESTO)
FRAC = 0.8                        # eje al 80 % del radio de celda (SUPUESTO)
TILT_MIN, TILT_MAX = 2.0, 12.0    # grados (SUPUESTO)

s = gpd.read_file(os.path.join(D, "sitios_%s_ajustado.gpkg" % TECH), layer="sitios")
filas = []
for _, r in s.iterrows():
    R = r["isd_m"] / math.sqrt(3)
    t = math.degrees(math.atan((r["altura_m"] - H_UE) / (FRAC * R)))
    t = min(max(t, TILT_MIN), TILT_MAX)
    for k, az0 in enumerate((0, 120, 240), start=1):
        filas.append({
            "sector_id": "%s_%d" % (int(r["id"]), k), "sitio_id": int(r["id"]), "sector": k,
            "zona": int(r["zona"]), "isd_m": r["isd_m"], "altura_m": r["altura_m"],
            "azimut_deg": (az0 + ROT) % 360, "tilt_elec_deg": round(t, 1), "tilt_mec_deg": 0.0,
            "x_utm": r["x_utm"], "y_utm": r["y_utm"], "lon": r["lon"], "lat": r["lat"],
            "geometry": Point(r["x_utm"], r["y_utm"])})
out = gpd.GeoDataFrame(filas, crs=s.crs)
gp = os.path.join(D, "sectores_%s.gpkg" % TECH)
out.to_file(gp, layer="sectores", driver="GPKG")
out.drop(columns="geometry").to_csv(os.path.join(D, "sectores_%s.csv" % TECH), index=False)

print("Tecnologia: %s | giro global: %.0f grados | sitios: %d | sectores: %d" % (TECH, ROT, len(s), len(out)))
print("\nTilt electrico por zona (0 = colchon):")
print(out.groupby("zona")["tilt_elec_deg"].agg(["min", "median", "max", "count"]).round(1))
print("\nAzimuts usados:", sorted(set(float(a) for a in out["azimut_deg"])))
print("Guardado:", gp, "y el CSV")