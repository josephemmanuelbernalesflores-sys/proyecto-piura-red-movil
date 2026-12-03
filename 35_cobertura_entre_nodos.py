"""Cobertura entre nodos: solape entre sitios vecinos, doble cobertura y distancia entre sitios.

Usa el mismo modelo que 23_rsrp.py (3GPP TR 38.901 UMa, mismos sectores y parametros), pero en vez de
quedarse solo con el mejor servidor, guarda por pixel el mejor y el segundo mejor SITIO (distintos).
Con eso mide:
  - Multiplicidad: cuantos sitios distintos llegan con RSRP >= -105 dBm en cada punto.
  - Diferencia entre el mejor y el segundo mejor sitio (zona de frontera / traspaso).
  - Distancia entre sitios vecinos (ISD) y densidad de sitios.

Uso (PowerShell, en la carpeta del repositorio):   python 35_cobertura_entre_nodos.py LTE    y luego   NR
Variable de entorno opcional: PIURA_DATOS (por defecto la carpeta datos del repositorio).
Salidas: datos\\cobertura_entre_nodos_<TECH>.csv, datos\\mapas\\mapa_multiplicidad_<TECH>.png, datos\\mapas\\mapa_solape_<TECH>.png
"""
import os, sys, time
import numpy as np
import pandas as pd
import rasterio
from scipy.spatial import cKDTree
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 35_cobertura_entre_nodos.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)

# ---- Parametros: identicos a 23_rsrp.py ----
P = {"LTE": dict(FC=1.8, PTX=46.0, G=18.0, NRB=100, FEEDER=0.5, O2I_Z1=16.647),
     "NR":  dict(FC=3.5, PTX=53.0, G=21.0, NRB=273, FEEDER=0.0, O2I_Z1=17.698)}[TECH]
H_UT, H_E, RMAX = 1.5, 1.0, 5000.0
VBW, SLA_V, A_H_MAX, A_MAX, HBW = 10.0, 20.0, 30.0, 30.0, 65.0
FOLIAGE = 1.0
O2I = {1: P["O2I_Z1"], 2: 0.0, 3: 0.0, 0: 0.0}
UMBRAL = -105.0
HOM = (3.0, 6.0)   # dB: margenes para considerar zona de frontera entre dos sitios
BEAMS = (TECH == "NR")
N_COL, N_FIL = 4, 4
BEAM_AZ = [-52.5, -37.5, -22.5, -7.5, 7.5, 22.5, 37.5, 52.5]
BEAM_DT = [0.0]

def _af(x, n):
    psi = np.pi * x
    den = n * np.sin(psi / 2)
    out = np.ones_like(psi, dtype=np.float64)
    ok = np.abs(den) > 1e-9
    out[ok] = (np.sin(n * psi[ok] / 2) / den[ok]) ** 2
    return np.maximum(out, 1e-4)
_phi = np.arange(-180.0, 180.25, 0.25)
_eh = -np.minimum(12 * (_phi / 65.0) ** 2, 30.0)
HLUT = _eh + np.max([10 * np.log10(_af(np.sin(np.radians(_phi)) - np.sin(np.radians(b)), N_COL)) for b in BEAM_AZ], axis=0)

def leer(nombre):
    with rasterio.open(os.path.join(D, nombre)) as s:
        return s.read(1), s.transform
cl, T = leer("clutter_utm25.tif")
msk = leer("mascara_diseno_25.tif")[0] > 0
zon = leer("zonas_auto_25.tif")[0]
H, W = cl.shape
xs = (T.c + (np.arange(W) + 0.5) * T.a).astype(np.float64)
ys = (T.f + (np.arange(H) + 0.5) * T.e).astype(np.float64)
perd = np.full((H, W), FOLIAGE, np.float32)
for z, v in O2I.items():
    perd[zon == z] += v

sec = pd.read_csv(os.path.join(D, "sectores_%s.csv" % TECH))
if "ptx_dbm" not in sec.columns:
    sec["ptx_dbm"] = P["PTX"]
RE_DB = 10 * np.log10(P["NRB"] * 12)
LF = 20 * np.log10(P["FC"])
n = int(RMAX / abs(T.a))
best1 = np.full((H, W), -np.inf, np.float32)   # mejor sitio
best2 = np.full((H, W), -np.inf, np.float32)   # segundo mejor sitio (distinto)
cuenta = np.zeros((H, W), np.int16)            # sitios con RSRP >= umbral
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
    sb = np.full(d2.shape, -np.inf, np.float32)     # mejor sector de ESTE sitio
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
        sb = np.maximum(sb, rsrp)
    b1, b2 = best1[ra:rb, ca:cb], best2[ra:rb, ca:cb]
    nuevo = sb > b1
    best2[ra:rb, ca:cb] = np.where(nuevo, b1, np.maximum(b2, sb))
    best1[ra:rb, ca:cb] = np.where(nuevo, sb, b1)
    cuenta[ra:rb, ca:cb] += (sb >= UMBRAL)
    if (k + 1) % 100 == 0:
        print("  sitios procesados: %d / %d (%.0f s)" % (k + 1, sec["sitio_id"].nunique(), time.time() - t0))

pix_km2 = abs(T.a * T.e) / 1e6
A = msk.sum() * pix_km2
def pct(m):
    return 100.0 * np.mean(m[msk])
b1m, b2m = best1, best2
delta = np.where(np.isfinite(b2m), b1m - b2m, np.nan)
filas = []
def add(nombre, valor, unidad):
    filas.append((nombre, round(float(valor), 2), unidad))

add("Area de diseno", A, "km2")
add("Cobertura con al menos 1 sitio (RSRP >= -105 dBm, sin sombra)", pct(cuenta >= 1), "% del area")
for kk in (2, 3):
    add("Cobertura con al menos %d sitios distintos" % kk, pct(cuenta >= kk), "% del area")
add("Cobertura con exactamente 1 sitio", pct(cuenta == 1), "% del area")
for h in HOM:
    add("Zona de frontera: mejor y segundo sitio a menos de %.0f dB (con mejor >= -105 dBm)" % h,
        pct((b1m >= UMBRAL) & (delta <= h)), "% del area")
add("Solape util de traspaso: segundo sitio >= -105 dBm y a menos de 6 dB del mejor",
    pct((b1m >= UMBRAL) & (b2m >= UMBRAL) & (delta <= 6.0)), "% del area")
dd = delta[msk & (b1m >= UMBRAL) & np.isfinite(delta)]
add("Diferencia mejor - segundo sitio, mediana", np.median(dd), "dB")
for z in (1, 2, 3):
    m = msk & (zon == z)
    if m.any():
        add("Z%d: cobertura con al menos 2 sitios" % z, 100.0 * np.mean(cuenta[m] >= 2), "% de la zona")

# distancia entre sitios vecinos
st = sec.groupby("sitio_id")[["x_utm", "y_utm"]].first().reset_index()
xy = st[["x_utm", "y_utm"]].values
dist, _ = cKDTree(xy).query(xy, k=2)
nn = dist[:, 1]
c = np.clip(((xy[:, 0] - T.c) / T.a).astype(int), 0, W - 1); r = np.clip(((xy[:, 1] - T.f) / T.e).astype(int), 0, H - 1)
en = msk[r, c]
add("Sitios en la zona de diseno", en.sum(), "sitios")
add("Distancia al sitio vecino mas cercano, mediana", np.median(nn[en]), "m")
add("Distancia al sitio vecino mas cercano, percentil 5", np.percentile(nn[en], 5), "m")
add("Distancia al sitio vecino mas cercano, percentil 95", np.percentile(nn[en], 95), "m")
rho = en.sum() / A
add("Densidad de sitios", rho, "sitios/km2")
add("ISD hexagonal equivalente = sqrt(2 / (sqrt(3) * densidad))", 1000 * np.sqrt(2.0 / (np.sqrt(3.0) * rho)), "m")

out = pd.DataFrame(filas, columns=["indicador", "valor", "unidad"])
out.to_csv(os.path.join(D, "cobertura_entre_nodos_%s.csv" % TECH), index=False, encoding="utf-8-sig")
print("\n== COBERTURA ENTRE NODOS | %s ==" % TECH)
print(out.to_string(index=False))

# ---- mapas ----
try:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    os.makedirs(os.path.join(D, "mapas"), exist_ok=True)
    ext = [T.c, T.c + W * T.a, T.f + H * T.e, T.f]
    def base(titulo, arr, cmap, norm, etiqueta, ticks, nombre):
        fig, ax = plt.subplots(figsize=(7, 5.2), dpi=200)
        im = ax.imshow(np.ma.masked_where(~msk, arr), extent=ext, cmap=cmap, norm=norm, interpolation="nearest")
        ax.scatter(xy[en, 0], xy[en, 1], s=3, c="k", linewidths=0)
        ax.set_title(titulo, fontsize=11); ax.set_xlabel("Este (m, UTM 17S)"); ax.set_ylabel("Norte (m)")
        rr, cc = np.where(msk); ax.set_xlim(T.c + cc.min() * T.a - 300, T.c + (cc.max() + 1) * T.a + 300); ax.set_ylim(T.f + (rr.max() + 1) * T.e - 300, T.f + rr.min() * T.e + 300)
        ax.ticklabel_format(style="plain"); ax.tick_params(labelsize=7); ax.set_aspect("equal")
        cb = fig.colorbar(im, ax=ax, shrink=0.8, ticks=ticks); cb.set_label(etiqueta)
        fig.tight_layout(); fig.savefig(os.path.join(D, "mapas", nombre)); plt.close(fig)
    cmap_n = ListedColormap(["#C8553D", "#F2A33A", "#9BC4CB", "#1C7C8C", "#0B2540"])
    base("%s: sitios que llegan con RSRP >= -105 dBm" % TECH, np.minimum(cuenta, 4), cmap_n,
         BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5], 5), "Numero de sitios (4 = 4 o mas)", [0, 1, 2, 3, 4], "mapa_multiplicidad_%s.png" % TECH)
    dl = np.where(b1m >= UMBRAL, np.minimum(delta, 12), np.nan)
    base("%s: diferencia entre el mejor y el segundo sitio" % TECH, dl, "viridis_r", matplotlib.colors.Normalize(0, 12),
         "Mejor - segundo (dB); bajo = zona de frontera", [0, 3, 6, 9, 12], "mapa_solape_%s.png" % TECH)
    print("Mapas: mapa_multiplicidad_%s.png, mapa_solape_%s.png (en datos\\mapas)" % (TECH, TECH))
except Exception as e:
    print("Mapas no generados:", e)
print("Listo en %.0f s. CSV: cobertura_entre_nodos_%s.csv" % (time.time() - t0, TECH))
