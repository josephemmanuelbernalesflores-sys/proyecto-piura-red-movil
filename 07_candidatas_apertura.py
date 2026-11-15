import geopandas as gpd
from shapely.geometry import MultiPolygon

GPKG = r"datos\zona_urbana_piura.gpkg"
z = gpd.read_file(GPKG, layer="urbana_200m")
g = z.geometry.iloc[0]
crs = z.crs

def partes(geom):
    return list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]

print("Original: huecos =", sum(len(p.interiors) for p in partes(g)),
      "| perímetro exterior = %.1f km" % (sum(p.exterior.length for p in partes(g)) / 1000))

for r in (300, 500, 750):
    ab = g.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)
    ps = [p for p in partes(ab) if p.area > 1e6]          # partes > 1 km²
    ps.sort(key=lambda p: p.area, reverse=True)
    main = ps[0].simplify(5)
    A, P, H = main.area / 1e6, main.length / 1000, main.convex_hull.area / 1e6
    minx, miny, maxx, maxy = main.bounds
    print("Apertura %d m: principal %.1f km² | perím %.1f km | solidez %.2f | huecos %d | partes>1km² %d | ext %.1f x %.1f km"
          % (r, A, P, A / H, len(main.interiors), len(ps), (maxx - minx) / 1000, (maxy - miny) / 1000))
    out = gpd.GeoDataFrame({"radio_m": [r], "area_km2": [round(A, 1)]}, geometry=[main], crs=crs)
    out.to_file(GPKG, layer="apertura_%dm" % r, driver="GPKG")
print("Capas guardadas: apertura_300m, apertura_500m, apertura_750m")