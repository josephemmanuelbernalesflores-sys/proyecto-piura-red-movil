import geopandas as gpd
import fiona
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

ruta_admin = _os.path.join(_BASE, "zona_piura_admin.gpkg")
ruta_urb = _os.path.join(_DATOS, "zona_urbana_piura.gpkg")


def unir(gdf):
    """Une geometrías; compatible con geopandas nuevo y viejo."""
    try:
        return gdf.geometry.union_all()
    except AttributeError:
        return gdf.geometry.unary_union


print("Capas en admin:", fiona.listlayers(ruta_admin))
print("Capas en urbana:", fiona.listlayers(ruta_urb))

admin = gpd.read_file(ruta_admin)
diseno = gpd.read_file(ruta_urb, layer="urbana_diseno")
print("CRS admin:", admin.crs, "| CRS diseño:", diseno.crs)
admin = admin.to_crs(diseno.crs)

print("Filas en admin:", len(admin))
print("Columnas admin:", list(admin.columns))

a = unir(admin)
d = unir(diseno)
d_km2 = d.area / 1e6

fuera = d.difference(a).area / 1e6
print("\n--- Diseño vs límite administrativo ---")
print("Admin total:            %.1f km²" % (a.area / 1e6))
print("Diseño total:           %.1f km²" % d_km2)
print("Diseño dentro de admin: %.2f km²" % (d.intersection(a).area / 1e6))
print("Diseño fuera de admin:  %.2f km²" % fuera)
print("Porcentaje fuera:       %.2f %%" % (100 * fuera / d_km2))

# Si la capa conserva los distritos por separado, medir cada uno
if len(admin) > 1:
    print("\n--- Cobertura por distrito (diseño dentro de cada uno) ---")
    cols_texto = [c for c in admin.columns if c != "geometry" and admin[c].dtype == object]
    etiqueta = cols_texto[0] if cols_texto else None
    for i, fila in admin.iterrows():
        nombre = fila[etiqueta] if etiqueta else "fila %d" % i
        g = fila.geometry
        print("%-25s admin %.1f km² | diseño dentro %.1f km²" % (
            nombre, g.area / 1e6, d.intersection(g).area / 1e6))
else:
    print("\nLa capa está disuelta (1 sola fila): no se puede separar por distrito.")