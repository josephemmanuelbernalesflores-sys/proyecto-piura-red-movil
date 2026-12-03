# 26_parametros_radio.py  --  PCI, PRACH y Tracking Areas por sector.   Uso: python 26_parametros_radio.py LTE|NR
# Variables de entorno opcionales (PowerShell:  $env:NCS = "23"; python 26_parametros_radio.py NR):
#   NCS             fuerza un Ncs de la tabla del PRACH (NR: NCS=46 reproduce el diseno anterior de 6 grupos)
#   DS_US           dispersion de retardo (us) que debe absorber el Ncs        [1.0]   SUPUESTO
#   DF_RA_KHZ       NR: separacion de subportadora del PRACH, 15 o 30 kHz      [30]    SUPUESTO
#   GUARD_MUESTRAS  muestras de guarda en el Ncs                               [2]     SUPUESTO
#   PCTL_RADIO      % de sectores de la zona de diseno que debe cubrir el Ncs  [95]
#   UMBRAL_FUERTE   contacto (px) desde el que una vecina es "fuerte"          [10]    SUPUESTO
#   LS_ITER         iteraciones de la busqueda local de N_ID2                  [400000]
#   PRESUPUESTO_SAT conflictos maximos por intento del solver SAT              [5000000]
# Mejoras (variables de entorno opcionales):
#   REF_PASOS       barridos de refinamiento de N_ID1 (reduce mod 4 / mod 6 ponderado)   [6]
#   TA_TOL          TA balanceadas: cada TA admite hasta (1+TA_TOL) x sitios/TA          [0.0]
import os, sys, math
import numpy as np
import pandas as pd
import rasterio
from scipy.cluster.vq import kmeans2
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))

if len(sys.argv) < 2:
    sys.exit("Uso: python 26_parametros_radio.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
# ---- SUPUESTOS (confirmar contra el Excel, hojas PCI_PRACH y Plan_*) ----
CFG = {"LTE": dict(NPCI=504, KSOFT=6, NTA=9),
       "NR":  dict(NPCI=1008, KSOFT=4, NTA=12)}[TECH]    # KSOFT: LTE mod 6 / NR mod 4 (v de los DM-RS del PBCH)
MIN_CONTACTO = 3   # pixeles de frontera para considerar vecinas (SUPUESTO)

# ---- PRACH: el Ncs se elige con el radio de servicio medido en el raster (parametros marcados SUPUESTO) ----
# Tablas Ncs, conjunto sin restriccion: TS 36.211 tabla 5.7.2-2 (LTE) y TS 38.211 tabla 6.3.3.1-7 (NR, L=139).
# Valores contrastados con copias secundarias de las tablas (no con el PDF oficial de 3GPP): confirmar antes de citar.
DF_RA_KHZ = float(os.environ.get("DF_RA_KHZ", 30))           # NR: separacion de subportadora del PRACH (15 o 30 kHz)  SUPUESTO
DS_US = float(os.environ.get("DS_US", 1.0))                  # dispersion de retardo que debe absorber el Ncs, en us   SUPUESTO
GUARD = int(os.environ.get("GUARD_MUESTRAS", 2))             # muestras de guarda en el Ncs                            SUPUESTO
PCTL_RADIO = float(os.environ.get("PCTL_RADIO", 95))         # % de sectores de la zona de diseno que el Ncs debe cubrir
NCS_FORZADO = os.environ.get("NCS")                          # NCS=46 reproduce el diseno anterior de NR
LS_ITER = int(os.environ.get("LS_ITER", 400000))             # iteraciones de la busqueda local de N_ID2
UMBRAL_FUERTE = int(os.environ.get("UMBRAL_FUERTE", 10))     # contacto (px) desde el que una vecina cuenta como "fuerte"  SUPUESTO
TAB = {"LTE": dict(L=839, raices=838, df=1250.0, ncs=[0, 13, 15, 18, 22, 26, 32, 38, 46, 59, 76, 93, 119, 167, 279, 419]),
       "NR": dict(L=139, raices=138, df=DF_RA_KHZ * 1e3, ncs=[0, 2, 4, 6, 8, 10, 12, 13, 15, 17, 19, 23, 27, 34, 46, 69])}[TECH]
C_LUZ = 299792458.0

sec = pd.read_csv(os.path.join(D, "sectores_%s.csv" % TECH))
sec["cod"] = sec["sitio_id"] * 10 + sec["sector"]
idx = {c: i for i, c in enumerate(sec["cod"])}
N = len(sec)
with rasterio.open(os.path.join(D, "servidor_%s.tif" % TECH)) as s:
    a = s.read(1); tr_ = s.transform

pares = []
for p, q in ((a[:, :-1], a[:, 1:]), (a[:-1, :], a[1:, :])):
    m = (p > 0) & (q > 0) & (p != q)
    pares.append(np.stack([np.minimum(p[m], q[m]), np.maximum(p[m], q[m])], 1))
pares = np.concatenate(pares)
u, cnt = np.unique(pares, axis=0, return_counts=True)
adj = [set() for _ in range(N)]
peso = {}
for (x, y), c in zip(u, cnt):
    if c >= MIN_CONTACTO and x in idx and y in idx:
        i, j = idx[x], idx[y]
        adj[i].add(j); adj[j].add(i); peso[(min(i, j), max(i, j))] = int(c)
for _, g in sec.groupby("sitio_id"):          # sectores del mismo sitio son vecinos
    ii = [idx[c] for c in g["cod"]]
    for i in ii:
        adj[i].update(j for j in ii if j != i)
same = {}
for _, g in sec.groupby("sitio_id"):
    ii = [idx[c] for c in g["cod"]]
    for i in ii:
        same[i] = [j for j in ii if j != i]
        for j in ii:
            if j != i:
                peso[(min(i, j), max(i, j))] = 10 ** 6   # mismo sitio: N_ID2 siempre distinto
grado = np.array([len(x) for x in adj])
print("%s | sectores: %d | pares vecinos: %d | grado medio %.1f (min %d, max %d) | sectores sin vecinas de raster: %d"
      % (TECH, N, grado.sum() // 2, grado.mean(), grado.min(), grado.max(),
         sum(1 for i in range(N) if len(adj[i]) <= 2)))
adj2 = []
for i in range(N):
    s2 = set()
    for j in adj[i]: s2 |= adj[j]
    adj2.append(s2 - adj[i] - {i})

X = sec["x_utm"].to_numpy(float); Y = sec["y_utm"].to_numpy(float)
orden = np.lexsort((sec["cod"].to_numpy(), -grado))

# ---------------- PCI ----------------
NP = CFG["NPCI"]
# Paso A: N_ID2 (= PCI mod 3) como coloreado de 3 colores del grafo de vecinas, con busqueda local
rng = np.random.default_rng(1)
vec = [np.array(sorted(adj[v]), int) for v in range(N)]
wv = [np.array([peso[(min(v, j), max(v, j))] for j in vec[v]], float) for v in range(N)]
def costo_total(col):
    return sum(wv[v][col[vec[v]] == col[v]].sum() for v in range(N)) / 2
try:
    from pysat.solvers import Glucose4
except ImportError:
    sys.exit("Falta el paquete python-sat. Instalalo con:  pip install python-sat   y vuelve a ejecutar.")
PRESUPUESTO = int(os.environ.get('PRESUPUESTO_SAT', 5000000))   # conflictos maximos por intento
INDET = [0]
aristas = sorted(((peso[(i, j)], i, j) for i in range(N) for j in adj[i] if i < j), reverse=True)   # mas fuertes primero
def colorear(K):
    """3-coloreado donde se respetan las K aristas mas fuertes (las del mismo sitio siempre). None si no existe o se agota el esfuerzo."""
    var = lambda v, k: v * 3 + k + 1
    sv = Glucose4()
    for v in range(N):
        sv.add_clause([var(v, 0), var(v, 1), var(v, 2)])
    for n_, (wij, i, j) in enumerate(aristas):
        if wij >= 10 ** 6 or n_ < K:
            for k in range(3): sv.add_clause([-var(i, k), -var(j, k)])
    sv.conf_budget(PRESUPUESTO)
    r = sv.solve_limited()
    mod = sv.get_model() if r else None
    sv.delete()
    if r is None:
        INDET[0] += 1                      # el solver se agoto: NO es prueba de que sea imposible
    if not mod: return None
    pos = set(x for x in mod if x > 0)
    return np.array([[k for k in range(3) if var(v, k) in pos][0] for v in range(N)])
M = len(aristas)
c2 = colorear(M)
if c2 is not None:
    print("Coloreado de N_ID2: PERFECTO, ninguna de las %d vecinas repite mod 3" % M)
else:
    # No existe coloreado perfecto: se agregan vecinas de la mas fuerte a la mas debil y se conserva cada una
    # mientras siga existiendo un coloreado valido (SAT incremental con supuestos).
    var = lambda v, k: v * 3 + k + 1
    sv = Glucose4()
    for v in range(N):
        sv.add_clause([var(v, 0), var(v, 1), var(v, 2)])
    base = 3 * N + 1
    aceptadas, rechazadas, modelo = [], [], None
    for n_, (wij, i, j) in enumerate(aristas):
        sel = base + n_
        for k in range(3):
            sv.add_clause([-sel, -var(i, k), -var(j, k)])
        if wij >= 10 ** 6:
            sv.add_clause([sel]); aceptadas.append(sel); continue          # mismo sitio: obligatorio
        sv.conf_budget(PRESUPUESTO)
        r = sv.solve_limited(assumptions=aceptadas + [sel])
        if r:
            aceptadas.append(sel); modelo = sv.get_model()
        else:
            rechazadas.append((wij, i, j))
            if r is None: INDET[0] += 1
    if modelo is None or any(sel not in set(x for x in modelo if x > 0) for sel in aceptadas[-1:]):
        sv.solve(assumptions=aceptadas); modelo = sv.get_model()
    pos = set(x for x in modelo if x > 0)
    c2 = np.array([[k for k in range(3) if var(v, k) in pos][0] for v in range(N)])
    sv.delete()
    k_ok = M - len(rechazadas)
    print("Coloreado de N_ID2: no existe uno perfecto para las %d vecinas. Se garantiza SIN mod 3 repetido para %d (%.1f %%), de las mas fuertes a las mas debiles; %d quedan como limitacion (contacto de frontera <= %d px)."
          % (M, k_ok, 100 * k_ok / M, len(rechazadas), max(r_[0] for r_ in rechazadas) if rechazadas else 0))
    if INDET[0]:
        print("NOTA: %d intentos se agotaron sin concluir. Sube PRESUPUESTO_SAT (ej. 50000000) para exprimir mas." % INDET[0])
# Paso A2: busqueda local (recocido simulado) que minimiza el contacto de frontera total en conflicto.
# Parte del coloreado SAT, no empeora nunca el costo y mantiene siempre distintos los sectores de un mismo sitio.
def conflictos(col):
    n = 0; w = 0.0
    for (i, j), p_ in peso.items():
        if p_ < 10 ** 6 and col[i] == col[j]:
            n += 1; w += p_
    return n, w
W_TOT = sum(p_ for p_ in peso.values() if p_ < 10 ** 6)
def w_ef(p_):
    """peso efectivo de la busqueda local: las vecinas fuertes pesan 1000 veces mas, asi no se cambian por varias debiles"""
    return p_ * 1000.0 if p_ >= UMBRAL_FUERTE else float(p_)
def objetivo(col):
    return sum(w_ef(p_) for (i, j), p_ in peso.items() if p_ < 10 ** 6 and col[i] == col[j])
def recocido(col0, iters, semilla=1, t0f=2.0):
    """Movimiento = reasignar al azar los colores de los sectores de UN sitio (permutacion de 0,1,2): asi las
    restricciones duras del sitio nunca se violan. Un cambio de color de un solo sector las rompe siempre."""
    rg = np.random.default_rng(semilla)
    col = [int(x) for x in col0]
    grupos_ = [g_.index.tolist() for _, g_ in sec.groupby("sitio_id")]
    ext = {}
    for s_ in range(N):
        ext[s_] = [(int(j), w_ef(float(w_))) for j, w_ in zip(vec[s_], wv[s_]) if w_ < 10 ** 6]
    def costo_sitio(S, colores):
        return sum(w_ for s_, c_ in zip(S, colores) for j, w_ in ext[s_] if col[j] == c_)
    act = sum(costo_sitio([s_], [col[s_]]) for s_ in range(N)) / 2.0
    mejor = col[:]; cmej = act
    if act <= 0:
        return np.array(mejor)
    pesos_ = [float(p_) for p_ in peso.values() if p_ < 10 ** 6]
    T0 = t0f * float(np.median(pesos_)); T1 = 0.05 * float(np.median(pesos_))
    ks = rg.integers(0, len(grupos_), iters); us = rg.random(iters)
    perms = rg.permuted(np.tile(np.arange(3), (iters, 1)), axis=1)
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / iters)
        S = grupos_[int(ks[it])]
        nuevos = [int(c_) for c_ in perms[it][:len(S)]]
        d = costo_sitio(S, nuevos) - costo_sitio(S, [col[s_] for s_ in S])
        if d <= 0 or us[it] < math.exp(-d / T):
            for s_, c_ in zip(S, nuevos):
                col[s_] = c_
            act += d
            if act < cmej - 1e-9:
                cmej = act; mejor = col[:]
    return np.array(mejor)
n0, w0 = conflictos(c2)
# candidatos: una corrida "fria" desde el SAT y varias desde arranques aleatorios factibles (permutacion de colores por sitio)
cands = [("SAT + recocido frio", recocido(c2, LS_ITER, 1, 0.5)), ("SAT", c2)]
for sem in (11, 12, 13):
    rg_ = np.random.default_rng(sem); r0 = np.zeros(N, int)
    for _, g_ in sec.groupby("sitio_id"):
        r0[g_.index.to_numpy()] = rg_.permutation(3)[:len(g_)]
    cands.append(("recocido desde aleatorio %d" % sem, recocido(r0, LS_ITER, sem, 2.0)))
nombre_, c2 = min(cands, key=lambda t_: (objetivo(t_[1]), conflictos(t_[1])[0]))
n1, w1 = conflictos(c2)
print("Busqueda local de N_ID2 (gana: %s): pares con mod 3 repetido %d -> %d | contacto en conflicto %.2f %% -> %.2f %% del total"
      % (nombre_, n0, n1, 100 * w0 / W_TOT, 100 * w1 / W_TOT))
# Paso B: N_ID1 para evitar colision/confusion (2 saltos) y mod 30 entre vecinas, y reducir el mod KSOFT
# (NR: PCI mod 4 = desplazamiento en frecuencia de los DM-RS del PBCH; LTE: mod 6) ponderado por contacto de frontera.
# 1) pasada voraz   2) barridos de refinamiento con TODAS las vecinas ya asignadas (el voraz solo ve las previas).
NID1 = NP // 3; pci = np.full(N, -1)
KS = CFG["KSOFT"]
REF_PASOS = int(os.environ.get("REF_PASOS", 6))
def _wk(w_):
    return w_ef(min(float(w_), 100.0))      # mismo sitio (peso 10**6) se acota para que no domine
def _puntaje(v):
    """Puntaje (menor es mejor) de cada N_ID1 candidato del sector v dadas las vecinas ya asignadas.
    Importancia: PCI prohibido (colision/confusion) >> mod 30 a 1 salto >> mod KS ponderado >> mod 30 a 2 saltos."""
    cand1 = np.arange(NID1); pc = 3 * cand1 + c2[v]
    nb = [(j, w_) for j, w_ in zip(vec[v], wv[v]) if pci[j] >= 0]
    p1 = np.array([pci[j] for j, _ in nb], int)
    w1 = np.array([_wk(w_) for _, w_ in nb], float)
    p2 = np.array([pci[j] for j in adj2[v] if pci[j] >= 0], int)
    proh = np.isin(pc, p1) | np.isin(pc, p2)
    m30_1 = np.bincount(p1 % 30, minlength=30)[pc % 30]
    m30_2 = np.bincount(p2 % 30, minlength=30)[pc % 30]
    mk = np.bincount(p1 % KS, weights=w1, minlength=KS)[pc % KS]
    return proh * 1e15 + m30_1 * 1e12 + mk * 1e4 + m30_2, pc, proh
for v in orden:
    sc_, pc_, proh_ = _puntaje(v)
    k_ = int(np.argmin(sc_)); pci[v] = pc_[k_]
    if proh_[k_]:
        print("AVISO: sin PCI libre para el sector", sec["sector_id"].iloc[v])
def _conf_k():
    n = nf = 0; w = 0.0
    for (i, j), p_ in peso.items():
        if p_ < 10 ** 6 and pci[i] % KS == pci[j] % KS:
            n += 1; w += p_; nf += int(p_ >= UMBRAL_FUERTE)
    return n, nf, w
n_a, nf_a, w_a = _conf_k()
for paso_ in range(REF_PASOS):
    cambios_ = 0
    for v in orden:
        sc_, pc_, proh_ = _puntaje(v)
        k_ = int(np.argmin(sc_)); act_ = np.nonzero(pc_ == pci[v])[0]
        if len(act_) and sc_[k_] < sc_[act_[0]] - 0.5:     # solo se mueve si mejora de verdad (evita vaivenes)
            pci[v] = pc_[k_]; cambios_ += 1
    if not cambios_:
        break
n_b, nf_b, w_b = _conf_k()
print("Refinamiento de N_ID1 (%d barridos): pares con mod %d repetido %d -> %d | vecinas fuertes (>= %d px) %d -> %d | contacto en conflicto %.2f %% -> %.2f %% del total"
      % (paso_ + 1, KS, n_a, n_b, UMBRAL_FUERTE, nf_a, nf_b, 100 * w_a / W_TOT, 100 * w_b / W_TOT))
sec["PCI"] = pci; sec["N_ID1"] = pci // 3; sec["N_ID2"] = pci % 3

# ---------------- PRACH (grupo de raices) ----------------
# 1) radio de servicio de cada sector, medido en el raster del servidor (percentil 99 de la distancia sitio-pixel)
f_, c_ = np.nonzero(a > 0)
xs_, ys_ = rasterio.transform.xy(tr_, f_, c_)
xs_ = np.asarray(xs_, float); ys_ = np.asarray(ys_, float)
cods = a[f_, c_]
cod_s = sec["cod"].to_numpy(); ord_c = np.argsort(cod_s); cs_ = cod_s[ord_c]
pos_ = np.clip(np.searchsorted(cs_, cods), 0, N - 1); ok_ = cs_[pos_] == cods
ii_ = ord_c[pos_[ok_]]
dpix = np.hypot(xs_[ok_] - X[ii_], ys_[ok_] - Y[ii_])
rad = pd.DataFrame({"i": ii_, "d": dpix}).groupby("i")["d"].quantile(0.99).reindex(range(N)).to_numpy()
en_dis = (sec["zona"].to_numpy() > 0) & ~np.isnan(rad)          # solo sectores de la zona de diseno (sin el buffer de +2 km)
R_PCT = float(np.percentile(rad[en_dis], PCTL_RADIO))
print("\n== PRACH %s: radio de servicio por sector (p99 de la distancia, zona de diseno, %d sectores): mediana %.0f m | p95 %.0f m | maximo %.0f m"
      % (TECH, en_dis.sum(), np.median(rad[en_dis]), np.percentile(rad[en_dis], 95), rad[en_dis].max()))
# 2) tabla de opciones de Ncs: secuencias por raiz, raices por celda (64 preambulos), grupos de reuso y radio que soporta
TS_ = 1.0 / (TAB["L"] * TAB["df"])
def info_ncs(n):
    por_raiz = TAB["L"] // n if n > 0 else 1
    raices = math.ceil(64 / por_raiz)
    radio = float("inf") if n == 0 else max((n - GUARD) * TS_ - DS_US * 1e-6, 0.0) * C_LUZ / 2
    return por_raiz, raices, TAB["raices"] // raices, radio
def ncs_minimo(d_m, ds_us):
    need = math.ceil((2 * d_m / C_LUZ + ds_us * 1e-6) / TS_) + GUARD
    cand = [n for n in TAB["ncs"] if n >= need and n > 0]
    return (cand[0] if cand else TAB["ncs"][-1]), need
print("Supuestos: Df_RA = %.2f kHz | dispersion de retardo %.1f us | guarda %d muestras | criterio: cubrir el p%.0f de los sectores (%.0f m)"
      % (TAB["df"] / 1e3, DS_US, GUARD, PCTL_RADIO, R_PCT))
print("Ncs minimo segun la dispersion de retardo supuesta: " + " | ".join(
    "%.1f us -> %d" % (ds, ncs_minimo(R_PCT, ds)[0]) for ds in (0.0, 0.5, 1.0, 2.0, 5.0)))
print("  Ncs  secuencias/raiz  raices/celda  grupos  radio_soportado_m  cubre_p%.0f" % PCTL_RADIO)
for n in TAB["ncs"]:
    if n == 0: continue
    pr, rz, gr, rr = info_ncs(n)
    print("  %3d  %15d  %12d  %6d  %17.0f  %s" % (n, pr, rz, gr, rr, "si" if rr >= R_PCT else "no"))
NCS = int(NCS_FORZADO) if NCS_FORZADO else ncs_minimo(R_PCT, DS_US)[0]
if NCS not in TAB["ncs"]:
    sys.exit("NCS=%d no esta en la tabla: usa uno de %s" % (NCS, TAB["ncs"]))
_, R_RAICES, NG, R_SOP = info_ncs(NCS)
print("Ncs elegido: %d%s -> %d raices por celda, %d grupos de reuso (radio soportado %.0f m)"
      % (NCS, " (forzado con NCS)" if NCS_FORZADO else "", R_RAICES, NG, R_SOP))
grp = np.full(N, -1)
for k, v in enumerate(orden):
    hechos = np.where(grp >= 0)[0]
    g1 = np.array([grp[j] for j in adj[v] if grp[j] >= 0], int)
    g2 = np.array([grp[j] for j in adj2[v] if grp[j] >= 0], int)
    cg1 = np.bincount(g1, minlength=NG); cg2 = np.bincount(g2, minlength=NG)
    dmin = np.full(NG, np.inf)
    if len(hechos):
        d = np.hypot(X[hechos] - X[v], Y[hechos] - Y[v])
        np.minimum.at(dmin, grp[hechos], d)
    grp[v] = np.lexsort((np.arange(NG), -dmin, cg2, cg1))[0]
if NG <= 64:
    # Pocos grupos (NR): el voraz puede dejar vecinas con el mismo grupo. Se reasigna con SAT incremental
    # (vecinas de la mas fuerte a la mas debil) y luego se reduce el reuso a 2 saltos manteniendo el de 1 salto.
    varg = lambda v, k: v * NG + k + 1
    svg = Glucose4()
    for v in range(N):
        svg.add_clause([varg(v, k) for k in range(NG)])
    baseg = NG * N + 1; acg, rechg, modg = [], 0, None
    for n_, (wij, i, j) in enumerate(aristas):
        sel = baseg + n_
        for k in range(NG):
            svg.add_clause([-sel, -varg(i, k), -varg(j, k)])
        svg.conf_budget(PRESUPUESTO)
        if svg.solve_limited(assumptions=acg + [sel]):
            acg.append(sel); modg = svg.get_model()
        else:
            rechg += 1
    if modg is None:
        svg.solve(assumptions=acg); modg = svg.get_model()
    posg = set(x for x in modg if x > 0)
    grp_sat = np.array([[k for k in range(NG) if varg(v, k) in posg][0] for v in range(N)])
    svg.delete()
    c1 = lambda g: sum(1 for i in range(N) for j in adj[i] if i < j and g[i] == g[j])
    if c1(grp_sat) < c1(grp):
        grp = grp_sat
    print("PRACH: %d vecinas con el mismo grupo tras SAT (%d aristas no satisfechas)" % (c1(grp), rechg))
    for _ in range(8):                       # barridos de mejora: cada cambio no empeora 1 salto y reduce 2 saltos
        cambios = 0
        for v in orden:
            g1 = np.array([grp[j] for j in adj[v]], int); g2 = np.array([grp[j] for j in adj2[v]], int)
            cg1 = np.bincount(g1, minlength=NG); cg2 = np.bincount(g2, minlength=NG)
            dmin = np.full(NG, 1e9)
            otros = np.arange(N) != v
            d = np.hypot(X[otros] - X[v], Y[otros] - Y[v])
            np.minimum.at(dmin, grp[otros], d)
            costo = 1e9 * cg1 + 1e3 * cg2 - np.minimum(dmin, 1e6) * 1e-3
            if costo.argmin() != grp[v] and costo.min() < costo[grp[v]] - 1e-9 and (cg1[costo.argmin()] <= cg1[grp[v]]):
                grp[v] = costo.argmin(); cambios += 1
        if not cambios: break
sec["PRACH_grupo"] = grp
if TECH == "LTE":
    sec["PRACH_raiz_logica"] = grp
else:
    sec["PRACH_raices"] = ["%d-%d" % (g * R_RAICES, g * R_RAICES + R_RAICES - 1) for g in grp]
sec["PRACH_Ncs"] = NCS

# ---------------- Tracking Areas (k-means balanceado sobre sitios) ----------------
# El k-means simple concentra el nucleo denso en pocas TA (cociente max/min de sitios 4.6 en NR), lo que carga el paging
# y los TAU de esas TA. Aqui cada TA admite como maximo (1 + TA_TOL) x (sitios / TA): la asignacion sitio -> TA se resuelve
# como problema de asignacion optima (Hungaro) con capacidad, y los centros se recalculan hasta converger.
# El numero de sitios por TA es un indicador de la carga de paging (aproxima el trafico; no se midio trafico por sitio).
from scipy.optimize import linear_sum_assignment
sitios = sec.groupby("sitio_id")[["x_utm", "y_utm"]].first()
P_ = sitios.to_numpy(float); n_s = len(P_); K_ = CFG["NTA"]
TA_TOL = float(os.environ.get("TA_TOL", 0.0))
cap_ = int(math.ceil(n_s / K_ * (1 + TA_TOL)))
np.random.seed(1)
_, lab0 = kmeans2(P_, K_, minit="++", seed=1)
cent = np.array([P_[lab0 == k].mean(0) if (lab0 == k).any() else P_[np.random.randint(n_s)] for k in range(K_)])
lab = lab0.copy()
for _it in range(100):
    d2_ = ((P_[:, None, :] - cent[None, :, :]) ** 2).sum(2)
    _, col_ = linear_sum_assignment(np.repeat(d2_, cap_, axis=1))      # cada TA ofrece cap_ plazas
    nuevo_ = col_ // cap_
    if np.array_equal(nuevo_, lab):
        break
    lab = nuevo_
    cent = np.array([P_[lab == k].mean(0) if (lab == k).any() else cent[k] for k in range(K_)])
print("\nTA balanceadas: capacidad %d sitios por TA (%.0f %% sobre el promedio %.1f), %d iteraciones" % (cap_, 100 * TA_TOL, n_s / K_, _it + 1))
ta_sitio = dict(zip(sitios.index, lab + 1))
sec["TA"] = sec["sitio_id"].map(ta_sitio)
sec["TAC"] = sec["TA"]    # PLACEHOLDER: el TAC real lo define el operador

# ---------------- Verificacion ----------------
pares_ok = [(i, j) for i in range(N) for j in adj[i] if i < j]
def tasa(f): return sum(f(i, j) for i, j in pares_ok)
print("\n== Verificacion PCI (%d pares de vecinas)" % len(pares_ok))
print("Colisiones (mismo PCI en vecinas):        %d" % tasa(lambda i, j: pci[i] == pci[j]))
conf = sum(1 for i in range(N) if len(set(pci[list(adj[i])])) < len(adj[i]))
print("Confusiones (2 vecinas de una celda con el mismo PCI): %d celdas" % conf)
for m in (30, 3, CFG["KSOFT"]):
    c = tasa(lambda i, j: pci[i] % m == pci[j] % m)
    print("Vecinas con igual PCI mod %-2d: %5d (%.1f %% de los pares)" % (m, c, 100 * c / len(pares_ok)))
print("PCI usados: %d de %d" % (len(set(pci)), NP))
c3 = [(i, j) for i, j in pares_ok if pci[i] % 3 == pci[j] % 3]
pw = np.array([peso[(i, j)] for i, j in pares_ok if peso[(i, j)] < 10 ** 6])
if c3:
    pc3 = np.array([peso[(i, j)] for i, j in c3])
    print("Contacto de frontera (px) mediana: todos los pares %.0f | pares con mod 3 repetido %.0f (si es menor, son vecinas debiles)" % (np.median(pw), np.median(pc3)))
wc3 = sum(peso[(i, j)] for i, j in c3 if peso[(i, j)] < 10 ** 6)
print("Mod 3 repetido ponderado por contacto de frontera: %.2f %% (cifra global por pares: %.1f %%)" % (100 * wc3 / W_TOT, 100 * len(c3) / len(pares_ok)))
for umbral in (10, 20):
    fuertes = [(i, j) for i, j in pares_ok if peso[(i, j)] >= umbral]
    cf = sum(1 for i, j in fuertes if pci[i] % 3 == pci[j] % 3)
    ck = sum(1 for i, j in fuertes if pci[i] % CFG["KSOFT"] == pci[j] % CFG["KSOFT"])
    print("  Solo vecinas con contacto >= %d px: %d pares, mod 3 repetido en %d (%.1f %%), mod %d repetido en %d (%.1f %%)"
          % (umbral, len(fuertes), cf, 100 * cf / max(len(fuertes), 1), CFG["KSOFT"], ck, 100 * ck / max(len(fuertes), 1)))
mismo = sum(1 for _, g in sec.groupby("sitio_id") if len(set(g["N_ID2"])) < len(g))
print("Sitios con 2 sectores de igual N_ID2 (mod 3): %d" % mismo)
print("\n== Verificacion PRACH (grupos: %d)" % NG)
print("Vecinas con el mismo grupo (1 salto): %d" % tasa(lambda i, j: grp[i] == grp[j]))
print("Pares a 2 saltos con el mismo grupo:  %d" % sum(1 for i in range(N) for j in adj2[i] if i < j and grp[i] == grp[j]))
dd = []
for g in set(grp):
    ii = np.where(grp == g)[0]
    if len(ii) > 1:
        dm = np.hypot(X[ii][:, None] - X[ii][None, :], Y[ii][:, None] - Y[ii][None, :]); dm[dm == 0] = np.inf
        dd.append(dm.min())
print("Distancia minima de reuso del mismo grupo: %s m" % (("%.0f" % min(dd)) if dd else "sin reuso"))
print("\n== Tracking Areas (%d)" % CFG["NTA"])
print(sec.groupby("TA")["sitio_id"].nunique().rename("sitios").to_string())
cruz = [(i, j) for i, j in pares_ok if sec["TA"].iloc[i] != sec["TA"].iloc[j]]
z1 = sum(1 for i, j in cruz if 1 in (sec["zona"].iloc[i], sec["zona"].iloc[j]))
print("Pares de vecinas que cruzan frontera de TA: %d (%.1f %%) | de ellos tocando Z1: %d" % (len(cruz), 100 * len(cruz) / len(pares_ok), z1))
sid_ = sec["sitio_id"].to_numpy(); ta_ = sec["TA"].to_numpy()
vs_ = {}
for i in range(N):
    for j in adj[i]:
        if sid_[i] != sid_[j]:
            vs_.setdefault(sid_[i], set()).add(sid_[j])
cuenta = sec.groupby("TA")["sitio_id"].nunique()
print("Sitios por TA: min %d | max %d | cociente max/min %.2f" % (cuenta.min(), cuenta.max(), cuenta.max() / cuenta.min()))
no_contiguas = []
for t in range(1, CFG["NTA"] + 1):
    st = set(sid_[ta_ == t]); vistos = set(); comp = 0
    for s0 in st:
        if s0 in vistos: continue
        comp += 1; pila = [s0]; vistos.add(s0)
        while pila:
            u_ = pila.pop()
            for w_ in vs_.get(u_, ()):
                if w_ in st and w_ not in vistos:
                    vistos.add(w_); pila.append(w_)
    if comp > 1: no_contiguas.append((t, comp))
print("TA formadas por mas de un bloque (no contiguas): %s" % (", ".join("TA %d (%d bloques)" % x for x in no_contiguas) if no_contiguas else "ninguna"))
print("TA que tocan Z1 (nucleo denso): %d de %d" % (sec.loc[sec["zona"] == 1, "TA"].nunique(), CFG["NTA"]))
tal = {t: sorted({t} | {int(sec["TA"].iloc[j]) for i, j in cruz if sec["TA"].iloc[i] == t} | {int(sec["TA"].iloc[i]) for i, j in cruz if sec["TA"].iloc[j] == t}) for t in range(1, CFG["NTA"] + 1)}
pd.DataFrame({"TA": list(tal), "TAL": [",".join(map(str, v)) for v in tal.values()]}).to_csv(os.path.join(D, "TAL_%s.csv" % TECH), index=False)
cols = ["sector_id", "sitio_id", "sector", "zona", "x_utm", "y_utm", "azimut_deg", "tilt_elec_deg", "PCI", "N_ID1", "N_ID2",
        "PRACH_raiz_logica" if TECH == "LTE" else "PRACH_raices", "PRACH_grupo", "PRACH_Ncs", "TA", "TAC"]
sec[cols].to_csv(os.path.join(D, "parametros_radio_%s.csv" % TECH), index=False)
print("\nGuardados: parametros_radio_%s.csv y TAL_%s.csv" % (TECH, TECH))