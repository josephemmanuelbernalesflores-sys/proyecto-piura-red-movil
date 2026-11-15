import geopandas as gpd

GPKG = r"datos\zona_urbana_piura.gpkg"
dis = gpd.read_file(GPKG, layer="cand_c600_o400")
sen = gpd.read_file(GPKG, layer="cand_c450_o300")
crs = dis.crs
g = dis.geometry.iloc[0]
s = sen.geometry.iloc[0]
calc = g.simplify(30).buffer(2000, quad_segs=4)

def guardar(geom, nombre):
    gpd.GeoDataFrame({"nombre": [nombre], "area_km2": [round(geom.area / 1e6, 1)]},
                     geometry=[geom], crs=crs).to_file(GPKG, layer=nombre, driver="GPKG")

guardar(g, "urbana_diseno")
guardar(s, "urbana_sens")
guardar(calc, "calculo_2km")

minx, miny, maxx, maxy = calc.bounds
print("Tipo de geometría de diseño:", g.geom_type)
print("Zona urbana de diseño: %.1f km²" % (g.area / 1e6))
print("Zona de sensibilidad:  %.1f km²" % (s.area / 1e6))
print("En sensibilidad y no en diseño: %.1f km²" % (s.difference(g).area / 1e6))
print("En diseño y no en sensibilidad: %.1f km²" % (g.difference(s).area / 1e6))
print("Zona de cálculo (+2 km): %.1f km²" % (calc.area / 1e6))
print("Caja de cálculo: %.1f x %.1f km" % ((maxx - minx) / 1000, (maxy - miny) / 1000))
print("Esquina inferior izquierda UTM: %.0f, %.0f" % (minx, miny))
print("Esquina superior derecha UTM:   %.0f, %.0f" % (maxx, maxy))
for px in (10, 25):
    print("Píxeles de %d m en la caja: %.2f millones" % (px, ((maxx - minx) / px) * ((maxy - miny) / px) / 1e6))
print("Centroide de diseño UTM 17S: %.0f, %.0f" % (g.centroid.x, g.centroid.y))