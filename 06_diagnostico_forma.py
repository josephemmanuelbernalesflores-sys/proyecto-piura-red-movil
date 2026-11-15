import math
import geopandas as gpd

z = gpd.read_file(r"datos\zona_urbana_piura.gpkg", layer="urbana_200m")
g = z.geometry.iloc[0]

A = g.area / 1e6
P = g.length / 1000
H = g.convex_hull.area / 1e6

print("Área:", round(A, 1), "km²")
print("Perímetro:", round(P, 1), "km (círculo de igual área: %.1f km)" % (2 * math.sqrt(math.pi * A)))
print("Solidez (área / envolvente convexa): %.2f  (1 = compacta)" % (A / H))
print("Compacidad (círculo = 1): %.2f" % (4 * math.pi * A / P**2))

# Apertura: quita las partes angostas (tentáculos) y mide cuánta área se va
for r in (300, 500, 750):
    ab = g.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)
    print("Apertura %d m -> %.1f km² (quita %.1f km²)" % (r, ab.area / 1e6, (g.area - ab.area) / 1e6))