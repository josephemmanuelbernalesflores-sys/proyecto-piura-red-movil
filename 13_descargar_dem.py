import math
import urllib.request
import urllib.error
import geopandas as gpd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"
ruta_urb = _os.path.join(_DATOS, "zona_urbana_piura.gpkg")
salida = _DATOS

# 1) Caja de cálculo en lon/lat
calc = gpd.read_file(ruta_urb, layer="calculo_2km").to_crs(4326)
minx, miny, maxx, maxy = calc.total_bounds
print("Caja lon/lat: lon %.3f a %.3f | lat %.3f a %.3f" % (minx, maxx, miny, maxy))

# 2) Tiles de 1x1 grado que la cubren (esquina inferior izquierda)
tiles = []
for lat in range(math.floor(miny), math.floor(maxy) + 1):
    for lon in range(math.floor(minx), math.floor(maxx) + 1):
        ns = "N" if lat >= 0 else "S"
        ew = "E" if lon >= 0 else "W"
        nombre = "Copernicus_DSM_COG_10_%s%02d_00_%s%03d_00_DEM" % (ns, abs(lat), ew, abs(lon))
        tiles.append(nombre)
print("Tiles necesarios:", tiles)

# 3) Verificar contra tileList.txt del bucket
with urllib.request.urlopen(BUCKET + "/tileList.txt", timeout=60) as r:
    lista = r.read().decode().split()
print("Tiles en tileList.txt:", len(lista))
for t in tiles:
    print(t, "->", "ESTÁ en la lista" if t in lista else "NO está en la lista")

# 4) Descargar solo los que estén
for t in tiles:
    if t not in lista:
        continue
    url = "%s/%s/%s.tif" % (BUCKET, t, t)
    destino = r"%s\%s.tif" % (salida, t)
    print("Descargando:", url)
    try:
        urllib.request.urlretrieve(url, destino)
        print("Guardado:", destino)
    except urllib.error.HTTPError as e:
        print("Error HTTP", e.code, "en", url)