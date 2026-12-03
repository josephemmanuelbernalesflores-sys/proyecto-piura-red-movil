# 40_montecarlo.py -- Monte Carlo de la cobertura de area.   Uso: python 40_montecarlo.py LTE|NR
#
# Parte A (validacion de la formula de Reudink/Jakes): para una celda circular ideal con perdida log-distancia y sombra
#   log-normal, compara la fraccion de area cubierta dada por la formula cerrada, por integracion numerica y por Monte Carlo
#   (con intervalo de confianza del 95 %). Verifica la implementacion de la formula; no usa datos de Piura ni lee el Excel.
# Parte B (Monte Carlo sobre el raster de Piura): toma el RSRP mediano de datos/rsrp_<TECH>.tif (ya incluye follaje y O2I),
#   sortea realizaciones de la sombra log-normal (sigma por zona, igual que 23_rsrp.py) y obtiene la DISTRIBUCION de la
#   cobertura de area (RSRP >= -105 dBm). Dos modelos de sombra:
#     - independiente por pixel: su media debe coincidir con la cifra analitica de 23_rsrp.py (comprobacion cruzada);
#     - correlacionada en el espacio (filtro gaussiano; la correlacion cae a 1/e a la distancia DCOR): no cambia la media,
#       pero si la dispersion entre realizaciones, que es lo que importa para saber si "95 %" es robusto.
# La distancia de correlacion es un SUPUESTO sin fuente (se barre en DCOR_LISTA); la sombra de pixeles vecinos de 25 m
# no es independiente en la realidad, por eso el modelo correlacionado es el mas realista.
# Variables de entorno opcionales (PowerShell:  $env:MC_N = "100"; python 40_montecarlo.py LTE):
#   MC_N          realizaciones por modelo                                  [300]
#   DCOR_LISTA    distancias de correlacion en m, separadas por comas       [25,50,100,200]   SUPUESTO
#   MC_VAL_N      puntos de la validacion de la parte A                     [2000000]
#   SEMILLA       semilla del generador                                     [1]
#   SIGMA_OVR     sigma de la sombra en la ciudad (dB)                      [8.0]  (igual que 23_rsrp.py)
# Salida: datos/montecarlo_<TECH>.csv, datos/reudink_validacion.csv y datos/mapas/montecarlo_<TECH>.png
import os, sys, math
import numpy as np

UMBRAL = -105.0
SIG_O2I_Z1 = 4.4          # sigma adicional O2I (igual que 23_rsrp.py)

# ---------------- Parte A ----------------
def reudink_cerrada(M, n, sigma):
    """Fraccion de area cubierta (Jakes). M = margen medio en el borde (dB) = potencia media en el borde - umbral;
    n = exponente de perdida; sigma = desvio de la sombra (dB)."""
    from scipy.special import erf
    a = -M / (sigma * math.sqrt(2)); b = 10 * n * math.log10(math.e) / (sigma * math.sqrt(2))
    return 0.5 * (1 - erf(a) + math.exp((1 - 2 * a * b) / b ** 2) * (1 - erf((1 - a * b) / b)))

def reudink_cuadratura(M, n, sigma):
    from scipy.integrate import quad
    from scipy.special import ndtr
    f = lambda x: 2 * x * ndtr((M - 10 * n * math.log10(x)) / sigma)
    return quad(f, 1e-12, 1.0, limit=200)[0]

def reudink_mc(M, n, sigma, N, rng):
    r = np.sqrt(rng.random(N))                         # punto uniforme en el disco
    ok = (M - 10 * n * np.log10(r) + sigma * rng.standard_normal(N)) >= 0
    p = ok.mean(); e = 1.96 * math.sqrt(p * (1 - p) / N)
    return p, e

def parte_a(N, rng, D):
    import pandas as pd
    filas = []
    print("\n== Parte A: formula de Reudink/Jakes frente a integracion numerica y Monte Carlo (%d puntos por caso)" % N)
    print("  sigma   n    M_borde   cerrada  cuadratura   Monte Carlo (IC 95 %)   dentro_IC")
    for sigma in (6.0, 8.0, 10.0):
        for n in (3.0, 3.5, 4.0):
            for M in (0.0, 4.0, 8.0):
                c = reudink_cerrada(M, n, sigma); q = reudink_cuadratura(M, n, sigma); p, e = reudink_mc(M, n, sigma, N, rng)
                dentro = abs(p - c) <= e
                filas.append(dict(sigma_dB=sigma, n=n, M_borde_dB=M, cerrada=round(c, 5), cuadratura=round(q, 5),
                                  mc=round(p, 5), ic95=round(e, 5), dentro_ic=dentro))
                print("  %4.1f  %3.1f  %6.1f   %7.4f   %8.4f   %8.4f +- %.4f      %s" % (sigma, n, M, c, q, p, e, "si" if dentro else "NO"))
    df = pd.DataFrame(filas); df.to_csv(os.path.join(D, "reudink_validacion.csv"), index=False)
    print("  Diferencia maxima formula cerrada - cuadratura: %.2e | casos dentro del IC 95 %%: %d de %d (se espera ~95 %%)"
          % ((df["cerrada"] - df["cuadratura"]).abs().max(), int(df["dentro_ic"].sum()), len(df)))

# ---------------- Parte B ----------------
def kernel_var(s_px):
    """varianza de un ruido blanco unitario tras un filtro gaussiano 2D de desviacion s_px (en pixeles)"""
    from scipy.ndimage import gaussian_filter
    n = int(8 * s_px) + 9
    d = np.zeros((n, n)); d[n // 2, n // 2] = 1.0
    k = gaussian_filter(d, s_px, mode="constant", truncate=5.0)
    return float((k ** 2).sum())

def campo_correlado(shape, s_px, rng, var):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(rng.standard_normal(shape), s_px, mode="reflect", truncate=5.0) / math.sqrt(var)

def resumen(c):
    c = np.asarray(c)
    return dict(media=c.mean(), desv=c.std(ddof=1), p2_5=np.percentile(c, 2.5), p97_5=np.percentile(c, 97.5),
                prob_ge_95=float(np.mean(c >= 95.0)))

def simular(r_full, sg_full, msk, N, dcor, pix_m, rng):
    """cobertura de area (%) en N realizaciones; dcor = 0 -> sombra independiente por pixel"""
    r = r_full[msk]; sg = sg_full[msk]
    out = np.empty(N)
    if dcor <= 0:
        for i in range(N):
            out[i] = 100 * np.mean(r + sg * rng.standard_normal(r.size) >= UMBRAL)
    else:
        s_px = dcor / 2.0 / pix_m                      # correlacion exp(-d^2 / (4 s^2)) = 1/e en d = 2 s = dcor
        var = kernel_var(s_px)
        for i in range(N):
            z = campo_correlado(r_full.shape, s_px, rng, var)[msk]
            out[i] = 100 * np.mean(r + sg * z >= UMBRAL)
    return out

def main():
    if len(sys.argv) < 2:
        sys.exit("Uso: python 40_montecarlo.py LTE|NR")
    TECH = sys.argv[1].upper()
    import pandas as pd, rasterio
    from scipy.special import ndtr
    BASE = os.environ.get("PIURA_BASE", os.path.dirname(os.path.abspath(__file__)))
    D = os.environ.get("PIURA_DATOS", os.path.join(BASE, "datos"))
    MC_N = int(os.environ.get("MC_N", 300)); SEMILLA = int(os.environ.get("SEMILLA", 1))
    DCORS = [float(x) for x in os.environ.get("DCOR_LISTA", "25,50,100,200").split(",") if x.strip()]
    rng = np.random.default_rng(SEMILLA)
    parte_a(int(os.environ.get("MC_VAL_N", 2000000)), rng, D)

    def leer(nombre):
        with rasterio.open(os.path.join(D, nombre)) as s:
            return s.read(1), s.transform
    rs, T = leer("rsrp_%s.tif" % TECH); msk = leer("mascara_diseno_25.tif")[0] > 0; zon = leer("zonas_auto_25.tif")[0]
    if not (rs.shape == msk.shape == zon.shape):
        sys.exit("Los rasters no tienen la misma forma: %s %s %s" % (rs.shape, msk.shape, zon.shape))
    pix_m = abs(T.a)
    sig_c = float(os.environ.get("SIGMA_OVR", 8.0))
    sg_full = np.where(zon == 1, math.hypot(sig_c, SIG_O2I_Z1), sig_c).astype(float)       # Z1 = O2I de baja perdida
    r_full = np.where(rs > -1000, rs, -200.0).astype(float)                                # -9999 = sin dato -> sin senal
    r = r_full[msk]; sg = sg_full[msk]
    analitica = 100 * float(np.mean(ndtr((r - UMBRAL) / sg)))
    print("\n== Parte B (%s): %d pixeles de la zona de diseno (%.1f km2), pixel %.0f m" % (TECH, r.size, r.size * pix_m ** 2 / 1e6, pix_m))
    print("Cobertura de area analitica recalculada aqui: %.2f %%" % analitica)
    try:
        ref = pd.read_csv(os.path.join(D, "sensibilidad_%s.csv" % TECH)); ref = float(ref.iloc[0]["m2"])
        print("Cifra de 29_sensibilidad.py (escenario base): %.2f %% | diferencia %+.2f puntos %s"
              % (ref, analitica - ref, "(coinciden)" if abs(analitica - ref) < 0.06 else "(REVISAR: el raster rsrp_%s.tif puede no corresponder al diseno final)" % TECH))
    except Exception as e:
        print("AVISO: no se pudo comparar con sensibilidad_%s.csv (%s)" % (TECH, e))
    modelos = [("independiente", 0.0)] + [("correlacionada", d) for d in DCORS]
    filas = []; series = {}
    print("\n  modelo           dcor_m   media    desv   p2.5    p97.5   P(cobertura >= 95 %%)   [%d realizaciones]" % MC_N)
    for nombre, d in modelos:
        c = simular(r_full, sg_full, msk, MC_N, d, pix_m, rng); res = resumen(c); series[(nombre, d)] = c
        filas.append(dict(tecnologia=TECH, modelo=nombre, dcor_m=d, N=MC_N, analitica=round(analitica, 3),
                          **{k: round(float(v), 3) for k, v in res.items()}))
        print("  %-15s %6.0f  %7.2f  %6.3f  %6.2f  %6.2f   %6.1f %%" % (nombre, d, res["media"], res["desv"], res["p2_5"], res["p97_5"], 100 * res["prob_ge_95"]))
    pd.DataFrame(filas).to_csv(os.path.join(D, "montecarlo_%s.csv" % TECH), index=False)
    # figura
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    paleta = ["#7F7F7F", "#9DC3E6", "#2E75B6", "#C55A11", "#1F3864"]
    for (k, c), col in zip(series.items(), paleta):
        ax.hist(c, bins=30, alpha=0.55, color=col, label="%s%s" % (k[0], "" if k[1] == 0 else " (%.0f m)" % k[1]))
    ax.axvline(95.0, color="black", ls="--", lw=1.2); ax.text(95.0, ax.get_ylim()[1] * 0.95, " meta 95 %", va="top", fontsize=8)
    ax.axvline(analitica, color="#C00000", lw=1.2); ax.text(analitica, ax.get_ylim()[1] * 0.80, " analitica %.2f %%" % analitica, fontsize=8, color="#C00000")
    ax.set_xlabel("Cobertura de area (RSRP >= -105 dBm), %"); ax.set_ylabel("Realizaciones")
    ax.set_title("%s: distribucion de la cobertura de area en %d realizaciones de la sombra" % (TECH, MC_N), fontsize=10)
    ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=0.25); fig.tight_layout()
    os.makedirs(os.path.join(D, "mapas"), exist_ok=True)
    fig.savefig(os.path.join(D, "mapas", "montecarlo_%s.png" % TECH), dpi=200)
    print("\nGuardados: datos/montecarlo_%s.csv, datos/reudink_validacion.csv y datos/mapas/montecarlo_%s.png" % (TECH, TECH))

if __name__ == "__main__":
    main()
