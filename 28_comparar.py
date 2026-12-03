"""28_comparar.py LTE|NR  -> graficos y tabla ANTES/DESPUES de la optimizacion.
Lee rsrp_/sinr_<TECH>_base.tif (diseno inicial, los crea 27_optimizar.py) y rsrp_/sinr_<TECH>.tif (optimizado).
Escribe mapas\\comparacion_<TECH>.png y comparacion_<TECH>.csv"""
import os, sys
import numpy as np, pandas as pd, rasterio
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.special import ndtr
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
if len(sys.argv) < 2: sys.exit("Uso: python 28_comparar.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
rd = lambda n: rasterio.open(os.path.join(D, n)).read(1)
msk = rd("mascara_diseno_25.tif") > 0; zon = rd("zonas_auto_25.tif")
SG = {1: float(np.hypot(8, 4.4)), 2: 8.0, 3: 8.0}; UMB = -105.0
sig = np.full(zon.shape, 8.0); sig[zon == 1] = SG[1]
def carga(sufijo):
    r = rd("rsrp_%s%s.tif" % (TECH, sufijo)).astype(float); s = rd("sinr_%s%s.tif" % (TECH, sufijo)).astype(float)
    r[r <= -9000] = np.nan; s[s <= -9000] = np.nan
    return r, s
datos = {"Antes": carga("_base"), "Despues": carga("")}
filas = []
for nom, (r, s) in datos.items():
    rr = np.where(np.isfinite(r[msk]), r[msk], -200)
    f = {"escenario": nom, "cobertura_area_%": 100 * np.mean(ndtr((rr - UMB) / sig[msk])),
         "RSRP_p5_dBm": np.percentile(rr, 5), "RSRP_p50_dBm": np.percentile(rr, 50)}
    sv = s[msk]; sv = sv[np.isfinite(sv)]
    f.update({"SINR_p5_dB": np.percentile(sv, 5), "SINR_p50_dB": np.percentile(sv, 50), "SINR_p95_dB": np.percentile(sv, 95)})
    for z in (1, 2, 3):
        m = msk & (zon == z)
        if m.any():
            rz = np.where(np.isfinite(r[m]), r[m], -200); f["cobertura_Z%d_%%" % z] = 100 * np.mean(ndtr((rz - UMB) / sig[m]))
    filas.append(f)
tab = pd.DataFrame(filas).round(2)
tab.to_csv(os.path.join(D, "comparacion_%s.csv" % TECH), index=False)
print(tab.T.to_string(header=False))
os.makedirs(os.path.join(D, "mapas"), exist_ok=True)
col = {"Antes": "#8a8f98", "Despues": "#0b6e4f"}
fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))
for nom, (r, s) in datos.items():
    v = np.sort(r[msk][np.isfinite(r[msk])]); ax[0].plot(v, np.arange(1, len(v) + 1) / len(v) * 100, color=col[nom], lw=2, label=nom)
    sv = s[msk]; sv = sv[np.isfinite(sv)]
    ax[1].hist(sv, bins=np.arange(-12, 36, 1), histtype="step", lw=2, color=col[nom], density=True, label=nom)
ax[0].axvline(UMB, color="crimson", ls="--", lw=1); ax[0].text(UMB + 1, 8, "-105 dBm", color="crimson", fontsize=9)
ax[0].set(title="CDF de RSRP (zona de diseno)", xlabel="RSRP (dBm)", ylabel="% del area", xlim=(-125, -60)); ax[0].grid(alpha=.3); ax[0].legend()
ax[1].set(title="Distribucion de SINR (carga completa)", xlabel="SINR (dB)", ylabel="densidad"); ax[1].grid(alpha=.3); ax[1].legend()
cols = ["cobertura_area_%"] + [c for c in tab.columns if c.startswith("cobertura_Z")]
etq = ["Total"] + [c.split("_")[1] for c in cols[1:]]
xp = np.arange(len(cols)); w = 0.38
for k, nom in enumerate(("Antes", "Despues")):
    vals = tab.loc[tab["escenario"] == nom, cols].iloc[0].to_numpy(float)
    b = ax[2].bar(xp + (k - .5) * w, vals, w, color=col[nom], label=nom)
    for xx, vv in zip(xp + (k - .5) * w, vals): ax[2].text(xx, vv + .3, "%.1f" % vv, ha="center", fontsize=8)
ax[2].axhline(95, color="crimson", ls="--", lw=1); ax[2].set_ylim(80, 100)
ax[2].set(title="Cobertura de area con sombra (meta 95 %)", ylabel="%"); ax[2].set_xticks(xp); ax[2].set_xticklabels(etq); ax[2].legend(loc="lower right")
fig.suptitle("%s: diseno inicial vs optimizado" % TECH, fontweight="bold"); fig.tight_layout()
out = os.path.join(D, "mapas", "comparacion_%s.png" % TECH); fig.savefig(out, dpi=200); print("Guardado:", out)