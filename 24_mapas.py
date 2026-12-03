import os, sys
import numpy as np
import rasterio
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 24_mapas.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
OUT = os.path.join(D, "mapas"); os.makedirs(OUT, exist_ok=True)
UMBRAL = -105.0

def leer(n):
    with rasterio.open(os.path.join(D, n)) as s:
        a = s.read(1).astype(float); nd = s.nodata
        if nd is not None: a[a == nd] = np.nan
        return a, s.transform
rs, T = leer("rsrp_%s.tif" % TECH)
sn, _ = leer("sinr_%s.tif" % TECH)
msk, _ = leer("mascara_diseno_25.tif"); msk = msk > 0
H, W = rs.shape
ext = (T.c, T.c + W * T.a, T.f + H * T.e, T.f)
dis = gpd.read_file(os.path.join(D, "zona_urbana_piura.gpkg"), layer="urbana_diseno")
sit = gpd.read_file(os.path.join(D, "sitios_%s_ajustado.gpkg" % TECH), layer="sitios")

# Escalas discretas (SUPUESTO de estilo: cortes tipo Atoll; los colores son mios)
RSRP_B = [-140, -120, -110, -105, -100, -95, -90, -80, -70, -40]
RSRP_C = ["#7f0000", "#d7301f", "#fc8d59", "#fdcc8a", "#ffffb2", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8"]
SINR_B = [-20, -5, 0, 5, 10, 15, 20, 30, 50]
SINR_C = ["#7f0000", "#d7301f", "#fc8d59", "#ffffb2", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8"]

def barra_escala(ax, km=2):
    x0 = ext[0] + 0.05 * (ext[1] - ext[0]); y0 = ext[2] + 0.05 * (ext[3] - ext[2])
    ax.add_patch(Rectangle((x0, y0), km * 1000, 150, fc="k", ec="k", zorder=10))
    ax.text(x0 + km * 500, y0 + 300, "%d km" % km, ha="center", fontsize=8, zorder=10,
            bbox=dict(fc="white", ec="none", alpha=.7, pad=1))

def flecha_norte(ax):
    x = ext[1] - 0.05 * (ext[1] - ext[0]); y = ext[3] - 0.25 * (ext[3] - ext[2])
    ax.annotate("N", xy=(x, y + 1200), xytext=(x, y), ha="center", fontsize=11, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="k", lw=2), zorder=10,
                bbox=dict(fc="white", ec="none", alpha=.7, pad=1))

def mapa(arr, bins, cols, titulo, etiqueta, archivo):
    fig, ax = plt.subplots(figsize=(10, 7.5))
    cm = ListedColormap(cols); nm = BoundaryNorm(bins, cm.N)
    im = ax.imshow(np.ma.masked_invalid(arr), extent=ext, cmap=cm, norm=nm, interpolation="nearest", zorder=1)
    dis.boundary.plot(ax=ax, color="k", lw=1.6, zorder=5)
    ax.scatter(sit["x_utm"], sit["y_utm"], s=5, marker="^", c="k", zorder=6, label="Sitios (%d)" % len(sit))
    ax.set_xlabel("Este UTM 17S (m)"); ax.set_ylabel("Norte UTM 17S (m)")
    ax.set_title(titulo, fontsize=12, fontweight="bold")
    ax.ticklabel_format(style="plain", useOffset=False); ax.tick_params(labelsize=7)
    ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3])
    cb = fig.colorbar(im, ax=ax, ticks=bins, shrink=.8, pad=.02); cb.set_label(etiqueta)
    barra_escala(ax); flecha_norte(ax)
    ax.legend(loc="lower right", fontsize=8)
    fig.text(.01, .01, "EPSG:32717 | contorno negro = zona de diseno | simulacion propia (Python)", fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, archivo), dpi=200); plt.close(fig)
    print("Guardado:", os.path.join(OUT, archivo))

mapa(rs, RSRP_B, RSRP_C, "RSRP %s - Piura Metropolitana" % TECH, "RSRP (dBm)", "mapa_RSRP_%s.png" % TECH)
mapa(sn, SINR_B, SINR_C, "SINR %s (carga completa) - Piura Metropolitana" % TECH, "SINR (dB)", "mapa_SINR_%s.png" % TECH)
# ---- RSRQ y throughput (si existen los .tif de 25_rsrq_thr.py) ----
RSRQ_B = [-30, -20, -17, -14, -12, -10.8, -9]
RSRQ_C = ["#7f0000", "#d7301f", "#fc8d59", "#ffffb2", "#c7e9b4", "#41b6c4"]
THR_B = [0, 1, 5, 20, 50, 100, 200, 500, 1000]
THR_C = ["#7f0000", "#d7301f", "#fc8d59", "#ffffb2", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8"]
for nom, b, c, tit, et in [("rsrq", RSRQ_B, RSRQ_C, "RSRQ %s (carga completa)", "RSRQ (dB)"),
                           ("thr", THR_B, THR_C, "Throughput maximo por usuario %s", "Mbps")]:
    f = "%s_%s.tif" % (nom, TECH)
    if os.path.exists(os.path.join(D, f)):
        a, _ = leer(f)
        mapa(a, b, c, (tit % TECH) + " - Piura Metropolitana", et, "mapa_%s_%s.png" % (nom.upper(), TECH))
# Histograma acumulado dentro de la zona de diseno
r = rs[msk]; r = r[np.isfinite(r)]
fig, ax = plt.subplots(figsize=(7, 4.5))
x = np.sort(r); y = 100 * (1 - np.arange(len(x)) / len(x))
ax.plot(x, y, lw=2, label="RSRP medio (mediana)")
ax.plot(x - 1.2816 * 8.0, y, lw=2, ls="--", label="con margen de sombra 10.3 dB")
ax.axvline(UMBRAL, color="r", ls=":"); ax.axhline(95, color="gray", ls=":")
ax.set_xlabel("RSRP (dBm)"); ax.set_ylabel("% del area con RSRP >= valor")
ax.set_title("Distribucion acumulada RSRP %s (zona de diseno)" % TECH); ax.grid(alpha=.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(OUT, "cdf_RSRP_%s.png" % TECH), dpi=200); plt.close(fig)
print("Guardado:", os.path.join(OUT, "cdf_RSRP_%s.png" % TECH))