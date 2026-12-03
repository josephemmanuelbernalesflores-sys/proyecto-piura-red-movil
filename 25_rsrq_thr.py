import os, sys
import numpy as np
import rasterio
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 25_rsrq_thr.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
# ---- SUPUESTOS (declararlos en el informe) ----
CFG = {"LTE": dict(NRB=100, SCS=15e3, ETA=0.6, CAP=4.4),   # 20 MHz, 64QAM aprox
       "NR":  dict(NRB=273, SCS=30e3, ETA=0.6, CAP=7.4)}[TECH]  # 100 MHz, 256QAM aprox
SINR_MIN = -10.0
SUF = os.environ.get("SUF", "")   # "_base": lee sinr_<TECH>_base.tif y escribe rsrq_/thr_<TECH>_base.tif (diseno inicial)
BW = CFG["NRB"] * 12 * CFG["SCS"]

def leer(n):
    with rasterio.open(os.path.join(D, n)) as s:
        a = s.read(1).astype(float); nd = s.nodata; prof = s.profile
        if nd is not None: a[a == nd] = np.nan
        return a, prof
sn, prof = leer("sinr_%s%s.tif" % (TECH, SUF))
msk = leer("mascara_diseno_25.tif")[0] > 0

lin = 10 ** (sn / 10.0)
# RSRQ con carga completa: RSRQ = (1/12) * RSRP / (RSRP + I + N) = (1/12) * SINR/(1+SINR)
rsrq = 10 * np.log10(lin / (1 + lin)) - 10 * np.log10(12)
# Throughput maximo por usuario (Shannon truncado, ocupando todo el ancho de banda)
se = np.clip(CFG["ETA"] * np.log2(1 + lin), 0, CFG["CAP"])
se = np.where(sn < SINR_MIN, 0, se)
thr = se * BW / 1e6   # Mbps

def guardar(n, a):
    p = prof.copy(); p.update(dtype="float32", nodata=-9999, compress="lzw")
    with rasterio.open(os.path.join(D, n), "w", **p) as d:
        d.write(np.where(np.isnan(a), -9999, a).astype("float32"), 1)
guardar("rsrq_%s%s.tif" % (TECH, SUF), rsrq)
guardar("thr_%s%s.tif" % (TECH, SUF), thr)

print("%s | BW %.1f MHz | eficiencia max %.1f b/s/Hz | factor %.2f" % (TECH, BW / 1e6, CFG["CAP"], CFG["ETA"]))
q = rsrq[msk]; q = q[np.isfinite(q)]; t = thr[msk]; t = t[np.isfinite(t)]
print("RSRQ percentiles 5/50/95: %s dB (maximo teorico a carga completa: -10.8 dB)" % np.round(np.percentile(q, [5, 50, 95]), 1))
print("Throughput max por usuario, percentiles 5/50/95: %s Mbps" % np.round(np.percentile(t, [5, 50, 95]), 1))
print("Area de diseno con SINR < %.0f dB (sin servicio): %.1f %%" % (SINR_MIN, 100 * np.mean(t == 0)))
print("Guardados: rsrq_%s%s.tif y thr_%s%s.tif" % (TECH, SUF, TECH, SUF))