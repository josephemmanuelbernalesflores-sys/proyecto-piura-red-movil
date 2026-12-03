# 39_tornado.py -- Diagrama de tornado de la sensibilidad de la cobertura de area (RSRP >= -105 dBm, con sombra).
# Lee datos/sensibilidad_LTE.csv y datos/sensibilidad_NR.csv (los genera 29_sensibilidad.py); no recalcula nada.
# Salida: datos/mapas/tornado_sensibilidad.png y datos/tornado_sensibilidad.csv
# Cada barra es la diferencia, en puntos porcentuales, entre un escenario con UN factor cambiado y el diseno actual.
# Los escenarios son los definidos en 29_sensibilidad.py (valores alternativos puntuales, no un barrido continuo);
# los escenarios combinados y el de carga de SINR no cambian la cobertura de area y no se grafican.
import os, sys, unicodedata
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.environ.get("PIURA_BASE", os.path.dirname(os.path.abspath(__file__)))
D = os.environ.get("PIURA_DATOS", os.path.join(BASE, "datos"))
META = 95.0
COL = "m2"          # cobertura de area con sombra log-normal (metrica 2 de 23_rsrp.py)

def norm(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()

# factor -> (nombre mostrado, [(prefijo del escenario, etiqueta del valor)])
FACTORES = [
    ("Desvio de la sombra (sigma)", [("sigma = 6 db", "6 dB"), ("sigma = 10 db", "10 dB")]),
    ("Altura de antena", [("hbs = 25 m (", "25 m")]),
    ("Follaje", [("foliage 3 db", "3 dB")]),
    ("Potencia de todos los sectores", [("potencia -3 db en todos", "-3 dB")]),
    ("Potencia solo en Z1", [("sin los +3 db de z1", "-3 dB")]),
    ("Perdida por clutter (supuesto)", [("perdida adicional por clutter", "3 / 1 / 1 dB")]),
]

def cargar(t):
    df = pd.read_csv(os.path.join(D, "sensibilidad_%s.csv" % t))
    df["k"] = df["escenario"].map(norm)
    base = df[df["k"].str.startswith("diseno actual")]
    if base.empty:
        sys.exit("%s: no encuentro la fila 'Diseno actual' en sensibilidad_%s.csv" % (t, t))
    b = float(base.iloc[0][COL])
    filas = []
    for nombre, opciones in FACTORES:
        for pref, etiqueta in opciones:
            m = df[df["k"].str.startswith(pref)]
            if m.empty:
                print("AVISO %s: sin escenario para '%s' (prefijo '%s')" % (t, nombre, pref)); continue
            v = float(m.iloc[0][COL])
            filas.append(dict(tecnologia=t, factor=nombre, valor=etiqueta, cobertura=v, base=b, delta=round(v - b, 2)))
    return b, pd.DataFrame(filas)

res = {t: cargar(t) for t in ("LTE", "NR")}
fig, ejes = plt.subplots(1, 2, figsize=(13, 5.2))
AZUL, NARANJA = "#2E75B6", "#C55A11"
for ax, t in zip(ejes, ("LTE", "NR")):
    b, d = res[t]
    if d.empty:
        ax.set_title("%s: sin datos" % t); continue
    peso = d.groupby("factor")["delta"].apply(lambda s: s.abs().max()).sort_values()
    for y, f in enumerate(peso.index):
        for _, r in d[d["factor"] == f].iterrows():
            ax.barh(y, r["delta"], color=AZUL if r["delta"] >= 0 else NARANJA, height=0.55)
            ax.text(r["delta"] + (0.06 if r["delta"] >= 0 else -0.06), y,
                    "%s: %.2f %%" % (r["valor"], r["cobertura"]),
                    va="center", ha="left" if r["delta"] >= 0 else "right", fontsize=8)
    ax.set_yticks(range(len(peso))); ax.set_yticklabels(peso.index, fontsize=9)
    ax.axvline(0, color="black", lw=1)
    ax.axvline(META - b, color="#7F7F7F", lw=1.2, ls="--")
    lim = max(d["delta"].abs().max(), abs(META - b)) * 1.6 + 0.3
    ax.set_xlim(-lim, lim)
    ax.set_title("%s: diseno actual %.2f %%  (linea punteada: meta de %d %%)" % (t, b, META), fontsize=10)
    ax.set_xlabel("Cambio de la cobertura de area (puntos porcentuales)")
    ax.grid(axis="x", alpha=0.25)
fig.suptitle("Sensibilidad de la cobertura de area (RSRP >= -105 dBm): un factor a la vez", fontsize=12)
fig.tight_layout()
os.makedirs(os.path.join(D, "mapas"), exist_ok=True)
fig.savefig(os.path.join(D, "mapas", "tornado_sensibilidad.png"), dpi=200)
tabla = pd.concat([res[t][1] for t in res], ignore_index=True)
tabla.to_csv(os.path.join(D, "tornado_sensibilidad.csv"), index=False)
print(tabla.to_string(index=False))
for t in res:
    b, d = res[t]
    if not d.empty:
        peor = d.loc[d["cobertura"].idxmin()]
        print("%s: peor caso individual = %s (%s), %.2f %%; margen frente a la meta de %d %%: %+.2f puntos (%s)"
              % (t, peor["factor"], peor["valor"], peor["cobertura"], META, peor["cobertura"] - META,
                 "cumple" if peor["cobertura"] >= META else "NO cumple"))
print("Guardados: datos/mapas/tornado_sensibilidad.png y datos/tornado_sensibilidad.csv")
