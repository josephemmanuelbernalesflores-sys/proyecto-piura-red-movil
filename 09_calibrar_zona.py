import geopandas as gpd
from shapely.geometry import MultiPolygon

GPKG = r"datos\zona_urbana_piura.gpkg"
z = gpd.read_file(GPKG, layer="urbana_200m")
base = z.geometry.iloc[0].simplify(10)
crs = z.crs
OBJ = 90.0

def partes(g):
    return list(g.geoms) if isinstance(g, MultiPolygon) else [g]

res = []
print("cierre+ apertura |  área km² | dif vs 90 | solidez | ext E-O x N-S")
for c in (0, 150, 300):
    cerr = base if c == 0 else base.buffer(c, quad_segs=4).buffer(-c, quad_segs=4)
    for o in (300, 500, 750):
        ab = cerr.buffer(-o, quad_segs=4).buffer(o, quad_segs=4)
        ps = sorted([p for p in partes(ab) if p.area > 1e6], key=lambda p: p.area, reverse=True)
        if not ps:
            continue
        m = ps[0].simplify(5)
        A = m.area / 1e6
        S = A / (m.convex_hull.area / 1e6)
        minx, miny, maxx, maxy = m.bounds
        print("  %3d  +   %3d     |  %6.1f   | %+6.1f %% |  %.2f   | %.1f x %.1f"
              % (c, o, A, (A - OBJ) / OBJ * 100, S, (maxx - minx) / 1000, (maxy - miny) / 1000))
        res.append((c, o, A, S, m))
        gpd.GeoDataFrame({"cierre_m": [c], "apertura_m": [o], "area_km2": [round(A, 1)]},
                         geometry=[m], crs=crs).to_file(GPKG, layer="cand_c%d_o%d" % (c, o), driver="GPKG")

ok = [r for r in res if r[3] >= 0.70]
if ok:
    b = min(ok, key=lambda r: abs(r[2] - OBJ))
    print("\nMejor (solidez>=0.70, más cerca de 90): cierre %d + apertura %d -> %.1f km²" % (b[0], b[1], b[2]))
print("Capas guardadas: cand_c{cierre}_o{apertura}")