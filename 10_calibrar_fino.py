import geopandas as gpd
import rasterio
from rasterio.mask import mask
from shapely.geometry import MultiPolygon, mapping

GPKG = r"datos\zona_urbana_piura.gpkg"
TIF = r"datos\worldcover_zona_utm.tif"
z = gpd.read_file(GPKG, layer="urbana_200m")
base = z.geometry.iloc[0].simplify(10)
crs = z.crs
OBJ = 90.0
src = rasterio.open(TIF)

def partes(g):
    return list(g.geoms) if isinstance(g, MultiPolygon) else [g]

def composicion(geom):
    arr, _ = mask(src, [mapping(geom)], crop=True, nodata=0, filled=True)
    a = arr[0]
    a = a[a > 0]
    n = a.size
    return 100 * (a == 50).sum() / n, 100 * (a == 60).sum() / n, 100 * (a == 40).sum() / n

print("cierre+apert | área km² | dif vs 90 | solidez | ext E-O x N-S | %constr | %árido | %cultivo")
for c in (300, 450, 600, 800):
    cerr = base.buffer(c, quad_segs=4).buffer(-c, quad_segs=4)
    for o in (200, 300, 400):
        ab = cerr.buffer(-o, quad_segs=4).buffer(o, quad_segs=4)
        ps = sorted([p for p in partes(ab) if p.area > 1e6], key=lambda p: p.area, reverse=True)
        if not ps:
            continue
        m = ps[0].simplify(5)
        A = m.area / 1e6
        S = A / (m.convex_hull.area / 1e6)
        minx, miny, maxx, maxy = m.bounds
        pc, pa, pcu = composicion(m)
        print(" %3d + %3d  | %6.1f   | %+6.1f %% |  %.2f   | %.1f x %.1f | %5.1f   | %5.1f  | %5.1f"
              % (c, o, A, (A - OBJ) / OBJ * 100, S, (maxx - minx) / 1000, (maxy - miny) / 1000, pc, pa, pcu))
        gpd.GeoDataFrame({"cierre_m": [c], "apertura_m": [o], "area_km2": [round(A, 1)]},
                         geometry=[m], crs=crs).to_file(GPKG, layer="cand_c%d_o%d" % (c, o), driver="GPKG")
print("Listo. Capas: cand_c300_o200, cand_c450_o300, etc.")