import os, sys, time
import numpy as np
import pandas as pd
import rasterio
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 23_rsrp.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)

# ---------------- PARAMETROS (tomados del Excel v3: Entradas, LinkBudget_LTE/NR, Zonas) ----------------
P = {
 "LTE": dict(FC=1.8, PTX=46.0, G=18.0, NRB=100, FEEDER=0.5, NF_UE=7.0, SCS=15e3, O2I_Z1=16.647),
 "NR":  dict(FC=3.5, PTX=53.0, G=21.0, NRB=273, FEEDER=0.0, NF_UE=7.0, SCS=30e3, O2I_Z1=17.698),
}[TECH]
H_UT = 1.5            # m (Excel)
H_E = 1.0             # m, altura efectiva para el punto de quiebre (SUPUESTO)
RMAX = 5000.0         # m, validez de 38.901 UMa
VBW = 10.0            # grados, apertura vertical del arreglo (SUPUESTO; verificar patron de antena)
SLA_V, A_H_MAX, A_MAX = 20.0, 30.0, 30.0
HBW = 65.0            # 38.901 Tabla 7.3-1
FOLIAGE = float(os.environ.get("FOLIAGE_OVR", 1.0))         # dB, Excel Entradas!B10
O2I = {1: P["O2I_Z1"], 2: 0.0, 3: 0.0, 0: 0.0}   # Excel hoja Zonas: Z1 interior baja perdida, Z2/Z3 exterior
O2I_ALTA = {"LTE": 26.988, "NR": 32.499}[TECH]   # dB, Excel LinkBudget_*: O2I total, edificio de alta perdida
O2I_MODE = os.environ.get("O2I_MODE", "diseno")  # diseno | exterior | interior | interior_alta
if O2I_MODE == "exterior":
    O2I = {z: 0.0 for z in (0, 1, 2, 3)}
elif O2I_MODE == "interior":
    O2I = {z: P["O2I_Z1"] for z in (0, 1, 2, 3)}
elif O2I_MODE == "interior_alta":
    O2I = {z: O2I_ALTA for z in (0, 1, 2, 3)}
elif O2I_MODE != "diseno":
    sys.exit("O2I_MODE desconocido: " + O2I_MODE)
SIG_CIUDAD, SIG_O2I_Z1 = float(os.environ.get("SIGMA_OVR", 8.0)), 4.4                # Excel: sigma ciudad 8 dB; sigma adicional O2I baja perdida 4.4 dB
SIGMA = {z: (float(np.hypot(SIG_CIUDAD, SIG_O2I_Z1)) if O2I[z] > 0 else SIG_CIUDAD) for z in (0, 1, 2, 3)}
UMBRAL = -105.0
# --- Sobrescrituras para optimizacion (27_optimizar.py). Por defecto = diseno base (todo en 0) ---
ROT_AZ = float(os.environ.get("ROT_AZ", 0))            # grados, se suma a todos los azimuts
DTILT_Z1 = float(os.environ.get("DTILT_Z1", 0))        # grados, sectores de sitios en Z1
DTILT_RESTO = float(os.environ.get("DTILT_RESTO", 0))  # grados, sectores del resto
DPTX_Z1 = float(os.environ.get("DPTX_Z1", 0))          # dB, potencia en sitios de Z1
DPTX_RESTO = float(os.environ.get("DPTX_RESTO", 0))    # dB
LOAD = float(os.environ.get("LOAD", 1.0))              # carga de la red: 1 = carga completa (pesimista); Excel: LTE 0.466, NR 0.025
CLUTTER = os.environ.get("CLUTTER", "0") == "1"        # 1 = perdida adicional por clase de uso de suelo (SUPUESTO)
CLUTTER_DB = {10: 3.0, 20: 1.0, 40: 1.0}               # ESA WorldCover: arbolado, arbustos, cultivo (dB extra sobre el modelo urbano). SUPUESTO del grupo, sin calibrar
SUF = "" if LOAD >= 1.0 else "_carga"
# --- NR Massive MIMO: haces SSB (aproximacion). Se activa por defecto en NR; NR_BEAMS=0 vuelve al sector equivalente fijo ---
BEAMS = (TECH == "NR") and os.environ.get("NR_BEAMS", "1") != "0"
N_COL, N_FIL = 4, 4                  # SUPUESTO: subarreglo de 4 columnas x 4 filas (0.5 lambda) para cada haz SSB
BEAM_AZ = [-52.5, -37.5, -22.5, -7.5, 7.5, 22.5, 37.5, 52.5]   # SUPUESTO: 8 haces SSB horizontales (cada 15 grados) respecto al azimut del sector
BEAM_DT = [0.0]                      # SUPUESTO: 1 haz vertical apuntado al tilt electrico (8 haces SSB por sector en total; maximo por verificar en TS 38.213)
def _af(x, n):
    """Factor de arreglo uniforme normalizado (potencia, pico = 1); x = sin(angulo) - sin(angulo de apuntamiento), d = 0.5 lambda."""
    psi = np.pi * x
    den = n * np.sin(psi / 2)
    out = np.ones_like(psi, dtype=np.float64)
    ok = np.abs(den) > 1e-9
    out[ok] = (np.sin(n * psi[ok] / 2) / den[ok]) ** 2
    return np.maximum(out, 1e-4)     # piso -40 dB
_phi = np.arange(-180.0, 180.25, 0.25)
_eh = -np.minimum(12 * (_phi / 65.0) ** 2, 30.0)                   # elemento, TR 38.901 Tabla 7.3-1 (HPBW 65, A_m 30)
HLUT = _eh + np.max([10 * np.log10(_af(np.sin(np.radians(_phi)) - np.sin(np.radians(b)), N_COL)) for b in BEAM_AZ], axis=0)
GUARDAR = os.environ.get("GUARDAR", "1") != "0"        # 0 = no escribe .tif (solo escenarios)
Z90 = 1.2816
# --------------------------------------------------------------------------------------

def leer(nombre):
    with rasterio.open(os.path.join(D, nombre)) as s:
        return s.read(1), s.profile, s.transform
cl, prof, T = leer("clutter_utm25.tif")
msk = leer("mascara_diseno_25.tif")[0] > 0
zon = leer("zonas_auto_25.tif")[0]
if not (cl.shape == msk.shape == zon.shape):
    sys.exit("Las rejillas no coinciden: %s %s %s" % (cl.shape, msk.shape, zon.shape))
H, W = cl.shape
print("Rejilla %d x %d | valores zonas: %s | pixeles diseno: %d" % (H, W, np.unique(zon), msk.sum()))

xs = (T.c + (np.arange(W) + 0.5) * T.a).astype(np.float64)
ys = (T.f + (np.arange(H) + 0.5) * T.e).astype(np.float64)
perd = np.full((H, W), FOLIAGE, np.float32)
if CLUTTER:
    for _c, _v in CLUTTER_DB.items():
        perd[cl == _c] += _v
    print("Perdida adicional por clutter ACTIVA (SUPUESTO): %s dB" % CLUTTER_DB)
sig = np.full((H, W), SIG_CIUDAD, np.float32)
for z, v in O2I.items():
    perd[zon == z] += v
    sig[zon == z] = SIGMA[z]

sec = pd.read_csv(os.path.join(D, os.environ.get("SEC_CSV", "sectores_%s.csv" % TECH)))
if os.environ.get("HBS_OVR"):
    sec["altura_m"] = float(os.environ["HBS_OVR"])      # sensibilidad: altura de antena BS (m)
_z1 = sec["zona"] == 1
sec["azimut_deg"] = (sec["azimut_deg"] + ROT_AZ) % 360
sec["tilt_elec_deg"] = np.clip(sec["tilt_elec_deg"] + np.where(_z1, DTILT_Z1, DTILT_RESTO), 0, 15)
if "ptx_dbm" not in sec.columns:
    sec["ptx_dbm"] = P["PTX"]
sec["ptx_dbm"] = sec["ptx_dbm"] + np.where(_z1, DPTX_Z1, DPTX_RESTO)
best = np.full((H, W), -np.inf, np.float32)
suma = np.zeros((H, W), np.float64)
serv = np.zeros((H, W), np.int32)
RE_DB = 10 * np.log10(P["NRB"] * 12)
LF = 20 * np.log10(P["FC"])
if BEAMS:
    print("NR con haces SSB (SUPUESTO): %d x %d haces, subarreglo %dx%d, ganancia pico %.1f dBi (Excel: ganancia efectiva del haz SSB)" % (len(BEAM_AZ), len(BEAM_DT), N_COL, N_FIL, P["G"]))
n = int(RMAX / abs(T.a))
t0 = time.time()
for k, (sid, g) in enumerate(sec.groupby("sitio_id")):
    x0, y0, hb = g["x_utm"].iloc[0], g["y_utm"].iloc[0], g["altura_m"].iloc[0]
    c0 = int((x0 - T.c) / T.a); r0 = int((y0 - T.f) / T.e)
    ra, rb = max(r0 - n, 0), min(r0 + n + 1, H)
    ca, cb = max(c0 - n, 0), min(c0 + n + 1, W)
    if ra >= rb or ca >= cb:
        continue
    dx = (xs[ca:cb][None, :] - x0).astype(np.float32)
    dy = (ys[ra:rb][:, None] - y0).astype(np.float32)
    d2 = np.maximum(np.hypot(dx, dy), 10.0)
    d3 = np.sqrt(d2 ** 2 + (hb - H_UT) ** 2)
    nlos = 13.54 + 39.08 * np.log10(d3) + LF - 0.6 * (H_UT - 1.5)
    dbp = 4 * (hb - H_E) * (H_UT - H_E) * P["FC"] * 1e9 / 3e8
    los = np.where(d2 <= dbp, 28.0 + 22 * np.log10(d3) + LF,
                   28.0 + 40 * np.log10(d3) + LF - 9 * np.log10(dbp ** 2 + (hb - H_UT) ** 2))
    pl = np.maximum(los, nlos)
    elev = np.degrees(np.arctan2(hb - H_UT, d2))
    bear = np.degrees(np.arctan2(dx, dy))
    ok = d2 <= RMAX
    for _, s in g.iterrows():
        dphi = (bear - s["azimut_deg"] + 180) % 360 - 180
        if BEAMS:
            hrel = np.interp(dphi, _phi, HLUT)
            tl = s["tilt_elec_deg"] + s["tilt_mec_deg"]
            ev = -np.minimum(12 * (elev / 65.0) ** 2, 30.0)
            se = np.sin(np.radians(elev))
            vrel = ev + np.max([10 * np.log10(_af(se - np.sin(np.radians(tl + d)), N_FIL)) for d in BEAM_DT], axis=0)
            gan = P["G"] - np.minimum(-(hrel + vrel), A_MAX)
        else:
            ah = np.minimum(12 * (dphi / HBW) ** 2, A_H_MAX)
            av = np.minimum(12 * ((elev - (s["tilt_elec_deg"] + s["tilt_mec_deg"])) / VBW) ** 2, SLA_V)
            gan = P["G"] - np.minimum(ah + av, A_MAX)
        rsrp = s["ptx_dbm"] - RE_DB + gan - P["FEEDER"] - pl - perd[ra:rb, ca:cb]
        rsrp = np.where(ok, rsrp, -np.inf).astype(np.float32)
        suma[ra:rb, ca:cb] += 10 ** (rsrp / 10.0)
        mejor = rsrp > best[ra:rb, ca:cb]
        best[ra:rb, ca:cb] = np.where(mejor, rsrp, best[ra:rb, ca:cb])
        serv[ra:rb, ca:cb] = np.where(mejor, int(sid) * 10 + int(s["sector"]), serv[ra:rb, ca:cb])
    if (k + 1) % 50 == 0:
        print("  sitios procesados: %d / %d (%.0f s)" % (k + 1, sec["sitio_id"].nunique(), time.time() - t0))

val = np.isfinite(best)
noise = 10 ** ((-174 + 10 * np.log10(P["SCS"]) + P["NF_UE"]) / 10.0)
lin_b = np.zeros((H, W)); lin_b[val] = 10 ** (best[val] / 10.0)
interf = np.maximum(suma - lin_b, 0) * LOAD
sinr = np.full((H, W), np.nan); sinr[val] = 10 * np.log10(lin_b[val] / (interf[val] + noise))
rs = np.where(val, best, np.nan)

def guardar(nombre, arr, dtype="float32", nodata=-9999):
    p = prof.copy(); p.update(dtype=dtype, count=1, nodata=nodata, compress="lzw")
    a = np.where(np.isnan(arr), nodata, arr).astype(dtype) if dtype == "float32" else arr
    with rasterio.open(os.path.join(D, nombre), "w", **p) as dst:
        dst.write(a, 1)
if GUARDAR:
    guardar("rsrp_%s.tif" % TECH, rs)
    guardar("sinr_%s%s.tif" % (TECH, SUF), sinr)
    guardar("servidor_%s.tif" % TECH, serv, "int32", 0)

pix_km2 = abs(T.a * T.e) / 1e6
print("\n== %s | pixeles diseno con senal: %d de %d | area diseno %.1f km2" % (TECH, np.isfinite(rs[msk]).sum(), msk.sum(), msk.sum() * pix_km2))
from scipy.special import ndtr
r = rs[msk]; r = np.where(np.isfinite(r), r, -200); sg = sig[msk]
print("Perdidas aplicadas: foliage %.1f dB en toda la zona + O2I %.3f dB en Z1 | sigma Z1 %.2f dB, resto %.1f dB" % (FOLIAGE, P["O2I_Z1"], SIGMA[1], SIG_CIUDAD))
print("1) RSRP >= %.0f dBm, caso mediano (sin sombra, como una prediccion determinista): %.1f %% del area" % (UMBRAL, 100 * np.mean(r >= UMBRAL)))
print("2) Cobertura de AREA con sombra log-normal (comparable con Reudink del Excel): %.1f %%  [meta 95 %%]" % (100 * np.mean(ndtr((r - UMBRAL) / sg))))
print("3) Area con probabilidad de cobertura >= 90 %% en cada punto (criterio de borde del Excel): %.1f %%" % (100 * np.mean(r - Z90 * sg >= UMBRAL)))
print("RSRP percentiles 5/50/95: %s dBm" % np.round(np.percentile(r, [5, 50, 95]), 1))
sn = sinr[msk]; sn = sn[np.isfinite(sn)]
print("SINR percentiles 5/50/95: %s dB" % np.round(np.percentile(sn, [5, 50, 95]), 1))
print("\nPor zona (metricas 1 / 2 / 3):")
for z in (1, 2, 3):
    m = msk & (zon == z)
    if m.any():
        rz = np.where(np.isfinite(rs[m]), rs[m], -200); sz = sig[m]
        print("  Z%d: %.1f %% / %.1f %% / %.1f %% (%d px)" % (z, 100 * np.mean(rz >= UMBRAL), 100 * np.mean(ndtr((rz - UMBRAL) / sz)), 100 * np.mean(rz - Z90 * sz >= UMBRAL), m.sum()))
_zm = {}
for z in (1, 2, 3):
    m = msk & (zon == z)
    rz = np.where(np.isfinite(rs[m]), rs[m], -200)
    _zm[z] = 100 * np.mean(ndtr((rz - UMBRAL) / sig[m]))
_sp = np.percentile(sn, [5, 50])
UMB_SINR = (-6.7, -3.0, 0.0, 3.0, 6.0, 10.0)   # dB, umbrales de referencia (ver 37_sinr_criterio.py)
print("SINRUMB|" + "|".join("%g:%.2f" % (u, 100 * np.mean(sn >= u)) for u in UMB_SINR))
print("RESUMEN|%s|%g|%g|%g|%g|%g|%.2f|%.2f|%.2f|%.1f|%.1f|%.2f|%.2f|%.2f|%.2f" % (TECH, ROT_AZ, DTILT_Z1, DTILT_RESTO, DPTX_Z1, DPTX_RESTO,
      100 * np.mean(r >= UMBRAL), 100 * np.mean(ndtr((r - UMBRAL) / sg)), 100 * np.mean(r - Z90 * sg >= UMBRAL),
      np.percentile(r, 5), _sp[0], _sp[1], _zm[1], _zm[2], _zm[3]))
print(("Guardados: rsrp_%s.tif, sinr_%s.tif, servidor_%s.tif | " % (TECH, TECH, TECH) if GUARDAR else "(sin guardar .tif) | ") + "%.0f s" % (time.time() - t0))