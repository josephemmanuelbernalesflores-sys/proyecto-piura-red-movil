import os, sys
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
CFG = {"LTE": dict(NPCI=504, NGRP=838, KSOFT=6, NTA=9),    # PRACH LTE: 1 raiz por celda (Ncs 13)
       "NR":  dict(NPCI=1008, NGRP=6, KSOFT=4, NTA=12)}[TECH]  # PRACH NR: 138 raices / 22 por celda = 6 grupos
MIN_CONTACTO = 3   # pixeles de frontera para considerar vecinas (SUPUESTO)

sec = pd.read_csv(os.path.join(D, "sectores_%s.csv" % TECH))
sec["cod"] = sec["sitio_id"] * 10 + sec["sector"]
idx = {c: i for i, c in enumerate(sec["cod"])}
N = len(sec)
with rasterio.open(os.path.join(D, "servidor_%s.tif" % TECH)) as s:
    a = s.read(1)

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
# Paso B: N_ID1 para evitar colision/confusion (2 saltos) y mod 30 entre vecinas
NID1 = NP // 3; pci = np.full(N, -1)
for v in orden:
    cand1 = np.arange(NID1); pc = 3 * cand1 + c2[v]
    p1 = np.array([pci[j] for j in adj[v] if pci[j] >= 0], int)
    p2 = np.array([pci[j] for j in adj2[v] if pci[j] >= 0], int)
    prohibido = np.isin(pc, p1) | np.isin(pc, p2)
    m30_1 = np.bincount(p1 % 30, minlength=30)[pc % 30]
    m30_2 = np.bincount(p2 % 30, minlength=30)[pc % 30]
    mk = np.bincount(p1 % CFG["KSOFT"], minlength=CFG["KSOFT"])[pc % CFG["KSOFT"]]
    clave = np.lexsort((cand1, mk, m30_2, m30_1, prohibido))
    pci[v] = pc[clave[0]]
    if prohibido[clave[0]]:
        print("AVISO: sin PCI libre para el sector", sec["sector_id"].iloc[v])
sec["PCI"] = pci; sec["N_ID1"] = pci // 3; sec["N_ID2"] = pci % 3

# ---------------- PRACH (grupo de raices) ----------------
NG = CFG["NGRP"]; grp = np.full(N, -1)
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
    sec["PRACH_raices"] = ["%d-%d" % (g * 22, g * 22 + 21) for g in grp]

# ---------------- Tracking Areas (k-means sobre sitios) ----------------
sitios = sec.groupby("sitio_id")[["x_utm", "y_utm"]].first()
np.random.seed(1)
_, lab = kmeans2(sitios.to_numpy(float), CFG["NTA"], minit="++", seed=1)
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
for umbral in (10, 20):
    fuertes = [(i, j) for i, j in pares_ok if peso[(i, j)] >= umbral]
    cf = sum(1 for i, j in fuertes if pci[i] % 3 == pci[j] % 3)
    print("  Solo vecinas con contacto >= %d px: %d pares, mod 3 repetido en %d (%.1f %%)" % (umbral, len(fuertes), cf, 100 * cf / max(len(fuertes), 1)))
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
tal = {t: sorted({t} | {int(sec["TA"].iloc[j]) for i, j in cruz if sec["TA"].iloc[i] == t} | {int(sec["TA"].iloc[i]) for i, j in cruz if sec["TA"].iloc[j] == t}) for t in range(1, CFG["NTA"] + 1)}
pd.DataFrame({"TA": list(tal), "TAL": [",".join(map(str, v)) for v in tal.values()]}).to_csv(os.path.join(D, "TAL_%s.csv" % TECH), index=False)
cols = ["sector_id", "sitio_id", "sector", "zona", "x_utm", "y_utm", "azimut_deg", "tilt_elec_deg", "PCI", "N_ID1", "N_ID2",
        "PRACH_raiz_logica" if TECH == "LTE" else "PRACH_raices", "PRACH_grupo", "TA", "TAC"]
sec[cols].to_csv(os.path.join(D, "parametros_radio_%s.csv" % TECH), index=False)
print("\nGuardados: parametros_radio_%s.csv y TAL_%s.csv" % (TECH, TECH))