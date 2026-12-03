"""30_informe_cobertura.py LTE|NR
Informe de prediccion: area por rango de RSRP / SINR (tabla CSV + histograma) y mapa de MEJOR SERVIDOR por sector.
Lee rsrp_/sinr_/servidor_<TECH>.tif y sectores_<TECH>.csv. Escribe informe_cobertura_<TECH>.csv y mapas\\mapa_servidor_<TECH>.png, hist_<TECH>.png"""
import os, sys
import numpy as np, pandas as pd, rasterio
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
if len(sys.argv) < 2: sys.exit("Uso: python 30_informe_cobertura.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
def rd(n):
    with rasterio.open(os.path.join(D, n)) as s: return s.read(1), s.transform
msk, T = rd("mascara_diseno_25.tif"); msk = msk > 0
r, _ = rd("rsrp_%s.tif" % TECH); s, _ = rd("sinr_%s.tif" % TECH); sv, _ = rd("servidor_%s.tif" % TECH)
r = np.where(r <= -9000, np.nan, r); s = np.where(s <= -9000, np.nan, s)
km2 = abs(T.a * T.e) / 1e6; tot = msk.sum() * km2
rows = []
def tabla(nombre, arr, bins, unidad):
    v = arr[msk]; v = v[np.isfinite(v)]
    h, _ = np.histogram(v, bins=bins)
    acum = 100 * (1 - np.cumsum(np.r_[0, h])[:-1] / max(len(v), 1))
    for i in range(len(h)):
        rows.append(dict(magnitud=nombre, desde=bins[i], hasta=bins[i + 1], unidad=unidad, area_km2=round(h[i] * km2, 2),
                         pct_area=round(100 * h[i] / max(len(v), 1), 2), pct_area_igual_o_mayor=round(acum[i], 2)))
    return h / max(len(v), 1) * 100
brs = [-140, -120, -110, -105, -100, -95, -90, -80, -60, -40]
bsi = [-30, -10, -5, 0, 5, 10, 15, 20, 30, 60]
hr = tabla("RSRP", r, brs, "dBm"); hs = tabla("SINR", s, bsi, "dB")
pd.DataFrame(rows).to_csv(os.path.join(D, "informe_cobertura_%s.csv" % TECH), index=False)
print("Zona de diseno: %.1f km2" % tot)
print(pd.DataFrame(rows).to_string(index=False))
os.makedirs(os.path.join(D, "mapas"), exist_ok=True)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
for a, h, b, tit, u in ((ax[0], hr, brs, "RSRP", "dBm"), (ax[1], hs, bsi, "SINR (carga completa)", "dB")):
    et = ["%g a %g" % (b[i], b[i + 1]) for i in range(len(h))]
    br = a.bar(range(len(h)), h, color="#2E75B6")
    for x, y in enumerate(h): a.text(x, y + .5, "%.1f" % y, ha="center", fontsize=8)
    a.set_xticks(range(len(h))); a.set_xticklabels(et, rotation=40, ha="right", fontsize=8)
    a.set(title="%s %s: %% del area de diseno por rango" % (tit, TECH), ylabel="% del area", xlabel=u); a.grid(axis="y", alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(D, "mapas", "hist_%s.png" % TECH), dpi=200); plt.close(fig)
# mapa de mejor servidor
sec = pd.read_csv(os.path.join(D, "sectores_%s.csv" % TECH))
pal = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990", "#dcbeff", "#9A6324", "#ffe119", "#800000", "#aaffc3", "#808000"]
cod = np.where(msk & (sv > 0), sv, 0)
sitio = cod // 10
col = np.where(cod > 0, (sitio * 7 + (cod % 10) * 3) % len(pal) + 1, 0)
img = ListedColormap(["#ffffff"] + pal)
H, W = col.shape
ext = (T.c, T.c + W * T.a, T.f + H * T.e, T.f)
rr_, cc_ = np.where(msk)
m_ = 8
r0, r1 = max(rr_.min() - m_, 0), min(rr_.max() + m_, H); c0, c1 = max(cc_.min() - m_, 0), min(cc_.max() + m_, W)
ext = (T.c + c0 * T.a, T.c + c1 * T.a, T.f + r1 * T.e, T.f + r0 * T.e)
sub = np.where(msk, col, 0)[r0:r1, c0:c1]
fig, a = plt.subplots(figsize=(10, 7.5))
a.imshow(sub, cmap=img, extent=ext, interpolation="nearest", vmin=0, vmax=len(pal))
st = sec.groupby("sitio_id")[["x_utm", "y_utm"]].first()
dentro = st[(st.x_utm > ext[0]) & (st.x_utm < ext[1]) & (st.y_utm > ext[2]) & (st.y_utm < ext[3])]
a.scatter(dentro.x_utm, dentro.y_utm, s=9, c="k", marker="^", linewidths=0)
a.contour(np.where(msk, 1, 0)[r0:r1, c0:c1], levels=[.5], extent=ext, origin="upper", colors="k", linewidths=1)
a.set_aspect("equal"); a.set_xlabel("Este UTM 17S (m)"); a.set_ylabel("Norte UTM 17S (m)")
a.set_title("Mapa de mejor servidor (%s): cada color es un sector, triangulos = sitios" % TECH, fontweight="bold")
fig.tight_layout()
fig.savefig(os.path.join(D, "mapas", "mapa_servidor_%s.png" % TECH), dpi=200)
print("Guardados: informe_cobertura_%s.csv, mapas\\hist_%s.png, mapas\\mapa_servidor_%s.png" % (TECH, TECH, TECH))