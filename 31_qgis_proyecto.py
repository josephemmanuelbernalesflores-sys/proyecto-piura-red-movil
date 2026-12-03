# 31_qgis_proyecto.py  -- se ejecuta DENTRO de QGIS (consola de Python), no en VS Code.
# Construye el proyecto "piura_final.qgz" con las capas finales, estilos propios y 4 mapas listos para el informe:
#   resultados\mapa_piura.pdf              LTE, SINR (mapa principal)
#   resultados\mapa_piura_RSRP_LTE.pdf     LTE, RSRP
#   resultados\mapa_piura_NR.pdf           NR, throughput
#   resultados\mapa_detalle_pci_LTE.pdf    acercamiento 1:10000 con sitios de reserva y etiquetas PCI
# Cada paso va protegido con try/except y al final se imprime que cargo y que fallo.
import os
from qgis.core import (QgsProject, QgsVectorLayer, QgsRasterLayer, QgsCoordinateReferenceSystem, QgsFillSymbol,
                       QgsMarkerSymbol, QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
                       QgsPalettedRasterRenderer, QgsProperty, QgsSingleSymbolRenderer, QgsRasterRange,
                       QgsCategorizedSymbolRenderer, QgsRendererCategory, QgsPalLayerSettings,
                       QgsVectorLayerSimpleLabeling, QgsTextFormat, QgsTextBufferSettings, QgsVectorLayerJoinInfo,
                       QgsCoordinateTransform, QgsRectangle, QgsPointXY, QgsUnitTypes)
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtCore import Qt

try:
    BASE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE = os.environ.get("PIURA_BASE") or os.getcwd()
BASE = os.environ.get("PIURA_BASE", BASE)
D = os.path.join(BASE, "datos")
SALIDA = os.path.join(BASE, "piura_final.qgz")
proyecto = QgsProject.instance()
proyecto.clear()
proyecto.setCrs(QgsCoordinateReferenceSystem("EPSG:32717"))
raiz = proyecto.layerTreeRoot()
informe = []
L = {}          # capas por nombre, para armar los mapas


def grupo(nombre):
    return raiz.addGroup(nombre)


def poner(capa, g, nombre, visible=True):
    if not capa.isValid():
        informe.append("FALLO  %s" % nombre); return None
    capa.setName(nombre)
    proyecto.addMapLayer(capa, False)
    nodo = g.addLayer(capa)
    nodo.setItemVisibilityChecked(visible)
    L[nombre] = capa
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
            alt = os.path.join(D, ruta)
            if os.path.exists(alt):
                informe.append("INFO   %s se toma de datos\\ (no esta en vista\\)" % ruta)
            else:
                informe.append("AVISO  no existe %s ni en vista\\ ni en datos\\" % ruta)
            rv = alt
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
SINR = [(-6.7, "#7f0000", "< -6.7 dB (sin conexion)"), (0, "#d73027", "-6.7 a 0 dB"), (5, "#fc8d59", "0 a 5"), (10, "#fee08b", "5 a 10"),
        (15, "#d9ef8b", "10 a 15"), (20, "#66bd63", "15 a 20"), (INF, "#1a9850", ">= 20 dB")]
RSRQ = [(-18, "#d73027", "< -18 dB"), (-15, "#fc8d59", "-18 a -15"), (-13, "#fee08b", "-15 a -13"), (-11.5, "#d9ef8b", "-13 a -11.5"),
        (INF, "#1a9850", ">= -11.5 dB")]
THR = {"LTE": [(5, "#d73027", "< 5 Mbps"), (10, "#fc8d59", "5 a 10"), (20, "#fee08b", "10 a 20"), (40, "#d9ef8b", "20 a 40"), (INF, "#1a9850", ">= 40 Mbps")],
       "NR": [(25, "#d73027", "< 25 Mbps"), (50, "#fc8d59", "25 a 50"), (100, "#fee08b", "50 a 100"), (200, "#d9ef8b", "100 a 200"), (INF, "#1a9850", ">= 200 Mbps")]}

# ---- 1. sitios y sectores (arriba) ----
g = grupo("Sitios y sectores")
# valores reales del campo 'origen': malla, completado, reserva (se aceptan tambien variantes antiguas)
COL_ORIGEN = {"malla": "#1F3864", "ajuste": "#2E75B6", "completar": "#2E7D32", "completado": "#2E7D32", "reserva": "#C00000"}
PALETA = ["#1F3864", "#2E7D32", "#C00000", "#7030A0", "#ED7D31", "#00B0F0"]
ESCALA_ETIQUETA_PCI = 12000      # las etiquetas de PCI aparecen a 1:12000 o mas cerca


def unir_parametros(capa, t):
    """une PCI/TAC de parametros_radio_<T>.csv a los sectores (campos p_PCI, p_TAC) para etiquetar"""
    try:
        uri = "file:///%s?delimiter=,&type=csv&detectTypes=no&geomType=none" % os.path.join(D, "parametros_radio_%s.csv" % t).replace("\\", "/")
        tabla = QgsVectorLayer(uri, "parametros_radio_%s" % t, "delimitedtext")
        if not tabla.isValid():
            informe.append("AVISO  no se pudo leer parametros_radio_%s.csv (sin etiquetas PCI)" % t); return False
        proyecto.addMapLayer(tabla, False)
        j = QgsVectorLayerJoinInfo()
        j.setJoinLayer(tabla); j.setJoinFieldName("sector_id"); j.setTargetFieldName("sector_id")
        j.setPrefix("p_"); j.setUsingMemoryCache(True)
        capa.addJoin(j)
        return True
    except Exception as e:
        informe.append("AVISO  union PCI fallo: %s" % e); return False


def etiquetar_pci(capa):
    try:
        l = QgsPalLayerSettings(); l.fieldName = "'PCI ' || \"p_PCI\""; l.isExpression = True
        f = QgsTextFormat(); f.setSize(7); f.setColor(QColor("#000000"))
        bu = QgsTextBufferSettings(); bu.setEnabled(True); bu.setSize(0.8); bu.setColor(QColor("#ffffff")); f.setBuffer(bu)
        l.setFormat(f)
        l.scaleVisibility = True; l.minimumScale = ESCALA_ETIQUETA_PCI; l.maximumScale = 0
        # una etiqueta por sector, desplazada hacia su azimut (6 mm) para que las 3 PCI de un sitio no se tapen
        try:
            try:
                from qgis.core import Qgis
                l.placement = Qgis.LabelPlacement.OverPoint          # QGIS 3.26 o mas reciente
            except (ImportError, AttributeError):
                l.placement = QgsPalLayerSettings.OverPoint          # versiones anteriores
            l.offsetUnits = QgsUnitTypes.RenderMillimeters
            dd = l.dataDefinedProperties()
            _P = getattr(QgsPalLayerSettings, "Property", QgsPalLayerSettings)
            dd.setProperty(_P.OffsetXY, QgsProperty.fromExpression(
                'array(6*sin(radians("azimut_deg")), 6*cos(radians("azimut_deg")))'))
            l.setDataDefinedProperties(dd)
        except Exception as e:
            informe.append("AVISO  desplazamiento de etiquetas PCI: %s" % e)
        capa.setLabeling(QgsVectorLayerSimpleLabeling(l)); capa.setLabelsEnabled(True)
    except Exception as e:
        informe.append("AVISO  etiquetas PCI: %s" % e)


for t, col in (("NR", "#1F3864"), ("LTE", "#C55A11")):
    c = vec("sectores_%s.gpkg" % t, g, "Sectores %s (azimut)" % t, False)
    if c:
        sm = QgsMarkerSymbol.createSimple({"name": "arrow", "color": col, "size": "5.5", "outline_color": "#ffffff", "outline_width": "0.2"})
        sm.setDataDefinedAngle(QgsProperty.fromField("azimut_deg")); c.setRenderer(QgsSingleSymbolRenderer(sm))
        if unir_parametros(c, t):
            etiquetar_pci(c)


def sitios_por_origen(t, visible):
    c = vec("sitios_%s_ajustado.gpkg" % t, g, "Sitios %s (por origen)" % t, visible, "sitios")
    if c is None:
        return
    idx = c.fields().indexOf("origen")
    if idx < 0:
        c.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "triangle", "color": "#000000", "size": "2.4", "outline_color": "#ffffff", "outline_width": "0.2"})))
        informe.append("AVISO  sitios %s sin campo 'origen': simbolo unico" % t); return
    valores = sorted(str(x) for x in c.uniqueValues(idx) if x not in (None, ""))
    cats = []
    for i, v in enumerate(valores):
        color = COL_ORIGEN.get(v.lower(), PALETA[i % len(PALETA)])
        sy = QgsMarkerSymbol.createSimple({"name": "triangle", "color": color, "size": "3.4" if v.lower() == "reserva" else "2.2",
                                           "outline_color": "#ffffff", "outline_width": "0.25"})
        cats.append(QgsRendererCategory(v, sy, "Sitio %s: %s" % (t, v)))
    c.setRenderer(QgsCategorizedSymbolRenderer("origen", cats))
    informe.append("INFO   origenes de sitios %s: %s" % (t, ", ".join(valores)))
    # capa auxiliar con solo las reservas, dibujada encima para que no las tape ningun otro sitio
    if "reserva" in [v.lower() for v in valores]:
        try:
            top = QgsVectorLayer(c.source(), "Sitios %s: reserva (encima)" % t, "ogr")
            top.setSubsetString("\"origen\" = 'reserva'")
            top.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
                {"name": "triangle", "color": "#C00000", "size": "3.4", "outline_color": "#ffffff", "outline_width": "0.25"})))
            poner(top, g, "Sitios %s: reserva (encima)" % t, visible)
        except Exception as e:
            informe.append("AVISO  capa de reservas %s: %s" % (t, e))


sitios_por_origen("NR", False)
sitios_por_origen("LTE", True)
for _n in ("Sectores NR (azimut)", "Sectores LTE (azimut)"):
    if _n in L:
        L[_n].setScaleBasedVisibility(True); L[_n].setMinimumScale(40000); L[_n].setMaximumScale(0)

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
    rampa(ras("sinr_%s.tif" % t, g, "SINR %s (dB, carga completa)" % t, t == "LTE"), SINR, sin_dato=-40)
    rampa(ras("rsrp_%s.tif" % t, g, "RSRP %s (dBm)" % t), RSRP, sin_dato=-150)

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

# ---- extension del lienzo ----
def extension_en_proyecto(capa, factor=1.0):
    tr = QgsCoordinateTransform(capa.crs(), proyecto.crs(), proyecto)
    e = tr.transformBoundingBox(capa.extent())
    if factor != 1.0:
        e.scale(factor)
    return e


try:
    if "Zona de calculo (+2 km)" in L:
        iface.mapCanvas().setExtent(extension_en_proyecto(L["Zona de calculo (+2 km)"])); iface.mapCanvas().refresh()
except Exception as e:
    informe.append("AVISO  no se pudo ajustar la extension: %s" % e)

# ---- layouts de impresion (PDF y PNG listos para el informe) ----
try:
    from qgis.core import (QgsPrintLayout, QgsLayoutItemMap, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutPoint,
                           QgsLayoutSize, QgsUnitTypes, QgsLayoutExporter, QgsLayoutItemScaleBar, QgsMapLayerLegendUtils)
    MM = QgsUnitTypes.LayoutMillimeters
    os.makedirs(os.path.join(BASE, "resultados"), exist_ok=True)
    NICE = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20]

    def capas(*nombres):
        return [L[n] for n in nombres if L.get(n) is not None]

    def limpiar_leyenda(lg, lista):
        """quita de la leyenda las lineas 'Banda 1 (Gray)' de los rasters"""
        try:
            m = lg.model()
            for c in lista:
                nl = m.rootGroup().findLayer(c.id())
                if nl is None:
                    continue
                nodos = m.layerLegendNodes(nl, False)
                textos = [str(n.data(Qt.DisplayRole) or "") for n in nodos]
                keep = [i for i, tx in enumerate(textos)
                        if not (tx.startswith("Banda") or tx.startswith("Band") or "Gray" in tx)]
                if len(keep) == len(nodos) and isinstance(c, QgsRasterLayer) and len(nodos) > 1:
                    keep = list(range(1, len(nodos)))      # respaldo: en estos rasters el nodo 0 es la linea de banda
                if len(keep) != len(nodos):
                    QgsMapLayerLegendUtils.setLegendNodeOrder(nl, keep)
                    m.refreshLayerLegend(nl)
                if isinstance(c, QgsRasterLayer):
                    informe.append("INFO   leyenda de %s: %d nodos %s -> quedan %d" % (c.name(), len(nodos), textos[:2], len(keep)))
            lg.adjustBoxSize(); lg.refresh()
        except Exception as e:
            informe.append("AVISO  no se pudo limpiar la leyenda: %s" % e)

    def crear_layout(nombre, titulo, en_mapa, en_leyenda, extension, escala, pdf, png=True):
        try:
            lay = QgsPrintLayout(proyecto); lay.initializeDefaults(); lay.setName(nombre)
            # mapa (columna izquierda); zoomToExtent respeta el tamano del marco
            mp = QgsLayoutItemMap(lay)
            mp.attemptMove(QgsLayoutPoint(8, 22, MM)); mp.attemptResize(QgsLayoutSize(215, 170, MM))
            mp.setLayers(en_mapa); mp.setKeepLayerSet(True); mp.setFrameEnabled(True)
            lay.addLayoutItem(mp)
            mp.zoomToExtent(extension)
            if escala:
                mp.setScale(escala)
            # titulo
            tt = QgsLayoutItemLabel(lay); tt.setText(titulo)
            tt.attemptMove(QgsLayoutPoint(8, 6, MM)); tt.attemptResize(QgsLayoutSize(280, 10, MM))
            f = tt.textFormat(); f.setSize(16); tt.setTextFormat(f); lay.addLayoutItem(tt)
            # leyenda manual (columna derecha): solo las capas elegidas
            lg = QgsLayoutItemLegend(lay); lg.setLinkedMap(mp); lg.setAutoUpdateModel(False)
            lg.setTitle("Leyenda")
            raiz_leyenda = lg.model().rootGroup(); raiz_leyenda.clear()
            for c in en_leyenda:
                raiz_leyenda.addLayer(c)
            lg.attemptMove(QgsLayoutPoint(227, 22, MM)); lay.addLayoutItem(lg)
            limpiar_leyenda(lg, en_leyenda)
            # barra de escala en km, con segmentos de ~18 mm
            sb = QgsLayoutItemScaleBar(lay); sb.setLinkedMap(mp)
            sb.setUnits(QgsUnitTypes.DistanceKilometers); sb.setUnitLabel("km")
            sb.setNumberOfSegmentsLeft(0); sb.setNumberOfSegments(3)
            objetivo = mp.scale() * 18 / 1e6                      # km que ocupan ~18 mm
            sb.setUnitsPerSegment(max([n for n in NICE if n <= objetivo] or [NICE[0]]))
            sb.attemptMove(QgsLayoutPoint(10, 195, MM)); lay.addLayoutItem(sb)
            # atribucion de OpenStreetMap y sistema de coordenadas
            pie = QgsLayoutItemLabel(lay)
            pie.setText("Mapa base: OpenStreetMap contributors. Sistema de coordenadas: WGS 84 / UTM 17S (EPSG:32717). Escala 1:%d (A4)." % round(mp.scale(), -2))
            pie.attemptMove(QgsLayoutPoint(90, 199, MM)); pie.attemptResize(QgsLayoutSize(200, 6, MM))
            fp = pie.textFormat(); fp.setSize(7); pie.setTextFormat(fp); lay.addLayoutItem(pie)
            proyecto.layoutManager().addLayout(lay)
            informe.append("OK     layout %s" % nombre)
            ex = QgsLayoutExporter(lay)
            ruta_pdf = os.path.join(BASE, "resultados", pdf)
            informe.append(("OK     PDF %s" % pdf) if ex.exportToPdf(ruta_pdf, QgsLayoutExporter.PdfExportSettings()) == 0 else "AVISO  no se pudo exportar %s" % pdf)
            if png:
                s = QgsLayoutExporter.ImageExportSettings(); s.dpi = 200
                ruta_png = ruta_pdf[:-4] + ".png"
                informe.append(("OK     PNG %s" % os.path.basename(ruta_png)) if ex.exportToImage(ruta_png, s) == 0 else "AVISO  no se pudo exportar el PNG de %s" % nombre)
        except Exception as e:
            informe.append("AVISO  layout %s no creado: %s" % (nombre, e))

    zd = L.get("Zona de diseno (90 km2)")
    ext_diseno = extension_en_proyecto(zd, 1.12) if zd else None
    N_BASE = ("Zona de diseno (90 km2)", "Zona de calculo (+2 km)")
    OSMN = ("OpenStreetMap",)
    TIT = "Piura - Red movil 4G LTE 1800 / 5G NR 3.5 GHz | UNP, Grupo 7"

    if ext_diseno is not None:
        # 1) LTE, SINR (mapa principal)
        crear_layout("Mapa_Piura_LTE_SINR", TIT + " | LTE: SINR",
                     capas("Sitios LTE: reserva (encima)", "Sitios LTE (por origen)", *N_BASE, "SINR LTE (dB, carga completa)", *OSMN),
                     capas("Sitios LTE (por origen)", *N_BASE, "SINR LTE (dB, carga completa)"),
                     ext_diseno, None, "mapa_piura.pdf")
        # 2) LTE, RSRP
        crear_layout("Mapa_Piura_LTE_RSRP", TIT + " | LTE: RSRP",
                     capas("Sitios LTE: reserva (encima)", "Sitios LTE (por origen)", *N_BASE, "RSRP LTE (dBm)", *OSMN),
                     capas("Sitios LTE (por origen)", *N_BASE, "RSRP LTE (dBm)"),
                     ext_diseno, None, "mapa_piura_RSRP_LTE.pdf")
        # 3) NR, throughput
        crear_layout("Mapa_Piura_NR_THR", TIT + " | NR: throughput",
                     capas("Sitios NR: reserva (encima)", "Sitios NR (por origen)", *N_BASE, "Throughput NR (Mbps)", *OSMN),
                     capas("Sitios NR (por origen)", *N_BASE, "Throughput NR (Mbps)"),
                     ext_diseno, None, "mapa_piura_NR.pdf")
        # 4) detalle 1:10000 centrado en un sitio de reserva LTE, con etiquetas PCI
        try:
            centro = None
            res = L.get("Sitios LTE: reserva (encima)")
            if res is not None:
                for ft in res.getFeatures():
                    p = ft.geometry().asPoint()
                    centro = QgsCoordinateTransform(res.crs(), proyecto.crs(), proyecto).transform(QgsPointXY(p.x(), p.y()))
                    break
            if centro is None:
                centro = ext_diseno.center()
                informe.append("AVISO  sin sitios de reserva: el detalle se centra en la zona de diseno")
            esc = 10000
            w, h = 215 * esc / 1000.0, 170 * esc / 1000.0            # metros que cubre el marco a esa escala
            ext_det = QgsRectangle(centro.x() - w / 2, centro.y() - h / 2, centro.x() + w / 2, centro.y() + h / 2)
            crear_layout("Detalle_PCI_LTE", TIT + " | Detalle LTE: sitios de reserva y PCI",
                         capas("Sitios LTE: reserva (encima)", "Sitios LTE (por origen)", "Sectores LTE (azimut)", "Zona de diseno (90 km2)",
                                "SINR LTE (dB, carga completa)", *OSMN),
                         capas("Sitios LTE (por origen)", "Sectores LTE (azimut)", "SINR LTE (dB, carga completa)"),
                         ext_det, esc, "mapa_detalle_pci_LTE.pdf")
        except Exception as e:
            informe.append("AVISO  detalle PCI no creado: %s" % e)
    else:
        informe.append("AVISO  sin zona de diseno: no se crearon los mapas")
except Exception as e:
    informe.append("AVISO  layouts no creados: %s" % e)

ok = proyecto.write(SALIDA)
print("\n".join(informe))
print("Proyecto guardado en %s: %s" % (SALIDA, ok))
