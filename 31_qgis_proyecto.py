# 31_qgis_proyecto.py  -- se ejecuta DENTRO de QGIS (consola de Python), no en VS Code.
# Construye un proyecto limpio "piura_final.qgz" con las capas finales y estilos propios.
# NO lo pude probar (no tengo QGIS aqui): cada capa se carga con try/except y al final imprime que cargo y que fallo.
import os
from qgis.core import (QgsProject, QgsVectorLayer, QgsRasterLayer, QgsCoordinateReferenceSystem, QgsFillSymbol,
                       QgsMarkerSymbol, QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
                       QgsPalettedRasterRenderer, QgsProperty, QgsSingleSymbolRenderer, QgsRasterRange)
from qgis.PyQt.QtGui import QColor
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)) if "__file__" in globals() else _os.getcwd())
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

D = _DATOS
SALIDA = _os.path.join(_BASE, "piura_final.qgz")
proyecto = QgsProject.instance()
proyecto.clear()
proyecto.setCrs(QgsCoordinateReferenceSystem("EPSG:32717"))
raiz = proyecto.layerTreeRoot()
informe = []

def grupo(nombre):
    return raiz.addGroup(nombre)

def poner(capa, g, nombre, visible=True):
    if not capa.isValid():
        informe.append("FALLO  %s" % nombre); return None
    capa.setName(nombre)
    proyecto.addMapLayer(capa, False)
    nodo = g.addLayer(capa)
    nodo.setItemVisibilityChecked(visible)
    informe.append("OK     %s" % nombre)
    return capa

def vec(ruta, g, nombre, visible=True, capa_interna=None):
    p = os.path.join(D, ruta) + ("|layername=%s" % capa_interna if capa_interna else "")
    try:
        return poner(QgsVectorLayer(p, nombre, "ogr"), g, nombre, visible)
    except Exception as e:
        informe.append("FALLO  %s (%s)" % (nombre, e)); return None

def ras(ruta, g, nombre, visible=False):
    try:
        rv = os.path.join(D, "vista", ruta)          # version recortada a la zona de diseno (32_rasters_vista.py)
        if not os.path.exists(rv):
            informe.append("AVISO  no existe vista\\%s: se usa el raster completo (ejecuta 32_rasters_vista.py)" % ruta)
            rv = os.path.join(D, ruta)
        return poner(QgsRasterLayer(rv, nombre), g, nombre, visible)
    except Exception as e:
        informe.append("FALLO  %s (%s)" % (nombre, e)); return None

def rampa(capa, items, opacidad=0.8, sin_dato=None):
    if capa is None: return
    if sin_dato is not None:   # valores de relleno fuera de la zona de calculo -> transparentes
        capa.dataProvider().setUserNoDataValue(1, [QgsRasterRange(-1e12, sin_dato)])
    sh = QgsColorRampShader()
    sh.setColorRampType(QgsColorRampShader.Discrete)
    sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), l) for v, c, l in items])
    fn = QgsRasterShader(); fn.setRasterShaderFunction(sh)
    r = QgsSingleBandPseudoColorRenderer(capa.dataProvider(), 1, fn)
    r.setOpacity(opacidad)
    capa.setRenderer(r)
    capa.triggerRepaint()

INF = float("inf")
RSRP = [(-105, "#d73027", "< -105 dBm (sin cobertura)"), (-100, "#fc8d59", "-105 a -100"), (-95, "#fee08b", "-100 a -95"),
        (-90, "#d9ef8b", "-95 a -90"), (-80, "#66bd63", "-90 a -80"), (INF, "#1a9850", ">= -80 dBm")]
SINR = [(0, "#d73027", "< 0 dB"), (5, "#fc8d59", "0 a 5"), (10, "#fee08b", "5 a 10"), (15, "#d9ef8b", "10 a 15"),
        (20, "#66bd63", "15 a 20"), (INF, "#1a9850", ">= 20 dB")]
RSRQ = [(-18, "#d73027", "< -18 dB"), (-15, "#fc8d59", "-18 a -15"), (-13, "#fee08b", "-15 a -13"), (-11.5, "#d9ef8b", "-13 a -11.5"),
        (INF, "#1a9850", ">= -11.5 dB")]
THR = {"LTE": [(5, "#d73027", "< 5 Mbps"), (10, "#fc8d59", "5 a 10"), (20, "#fee08b", "10 a 20"), (40, "#d9ef8b", "20 a 40"), (INF, "#1a9850", ">= 40 Mbps")],
       "NR": [(25, "#d73027", "< 25 Mbps"), (50, "#fc8d59", "25 a 50"), (100, "#fee08b", "50 a 100"), (200, "#d9ef8b", "100 a 200"), (INF, "#1a9850", ">= 200 Mbps")]}

# ---- 1. sitios y sectores (arriba) ----
g = grupo("Sitios y sectores")
c = vec("sectores_NR.gpkg", g, "Sectores NR (azimut)", True)
if c:
    s = QgsMarkerSymbol.createSimple({"name": "arrow", "color": "#1F3864", "size": "3.2", "outline_color": "#ffffff", "outline_width": "0.2"})
    s.setDataDefinedAngle(QgsProperty.fromField("azimut_deg")); c.setRenderer(QgsSingleSymbolRenderer(s))
c = vec("sectores_LTE.gpkg", g, "Sectores LTE (azimut)", False)
if c:
    s = QgsMarkerSymbol.createSimple({"name": "arrow", "color": "#C55A11", "size": "3.2", "outline_color": "#ffffff", "outline_width": "0.2"})
    s.setDataDefinedAngle(QgsProperty.fromField("azimut_deg")); c.setRenderer(QgsSingleSymbolRenderer(s))
for t, col in (("NR", "#000000"), ("LTE", "#7F3F00")):
    c = vec("sitios_%s_ajustado.gpkg" % t, g, "Sitios %s" % t, t == "NR")
    if c:
        c.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "triangle", "color": col, "size": "2.2", "outline_color": "#ffffff", "outline_width": "0.2"})))

for _n in ("Sectores NR (azimut)", "Sectores LTE (azimut)", "Sitios NR", "Sitios LTE"):
    for _c in proyecto.mapLayersByName(_n):
        _c.setScaleBasedVisibility(True); _c.setMinimumScale(60000); _c.setMaximumScale(0)   # solo se dibujan con zoom cercano

# ---- 2. limites ----
g = grupo("Limites")
c = vec("zona_urbana_piura.gpkg", g, "Zona de diseno (90 km2)", True, "urbana_diseno")
if c:
    c.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#000000", "outline_width": "0.9"})))
c = vec("zona_urbana_piura.gpkg", g, "Zona de calculo (+2 km)", True, "calculo_2km")
if c:
    c.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#1F3864", "outline_width": "0.5", "outline_style": "dash"})))

# ---- 3. resultados ----
for t in ("NR", "LTE"):
    g = grupo("Resultados %s" % t)
    rampa(ras("thr_%s.tif" % t, g, "Throughput %s (Mbps)" % t), THR[t])
    rampa(ras("rsrq_%s.tif" % t, g, "RSRQ %s (dB)" % t), RSRQ, sin_dato=-40)
    rampa(ras("sinr_%s.tif" % t, g, "SINR %s (dB, carga completa)" % t), SINR, sin_dato=-40)
    rampa(ras("rsrp_%s.tif" % t, g, "RSRP %s (dBm)" % t, t == "NR"), RSRP, sin_dato=-150)

# ---- 4. zonas Z1/Z2/Z3 (raster) ----
g = grupo("Zonas")
c = ras("zonas_auto_25.tif", g, "Zonas Z1 / Z2 / Z3", False)
if c:
    cl = [QgsPalettedRasterRenderer.Class(1, QColor("#6a3d9a"), "Z1 nucleo denso"), QgsPalettedRasterRenderer.Class(2, QColor("#33a02c"), "Z2 consolidado"),
          QgsPalettedRasterRenderer.Class(3, QColor("#ff7f00"), "Z3 periurbano")]
    r = QgsPalettedRasterRenderer(c.dataProvider(), 1, cl); r.setOpacity(0.45); c.setRenderer(r)

# ---- 5. mapa base (abajo) ----
g = grupo("Mapa base")
osm = QgsRasterLayer("type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0", "OpenStreetMap", "wms")
poner(osm, g, "OpenStreetMap", True)

# ---- extension y guardado ----
try:
    lim = proyecto.mapLayersByName("Zona de calculo (+2 km)")
    if lim:
        iface.mapCanvas().setExtent(lim[0].extent()); iface.mapCanvas().refresh()
except Exception as e:
    informe.append("AVISO  no se pudo ajustar la extension: %s" % e)
ok = proyecto.write(SALIDA)
print("\n".join(informe))
print("Proyecto guardado en %s: %s" % (SALIDA, ok))