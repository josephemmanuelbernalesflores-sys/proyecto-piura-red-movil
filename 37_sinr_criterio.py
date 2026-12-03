"""37_sinr_criterio.py LTE|NR
% del area de diseno que cumple cada umbral de SINR, a distintas cargas de la red, sobre el diseno optimizado actual.
Requiere el parche aplicar_parche_sinr.py. No guarda .tif. Escribe sinr_criterio_<TECH>.csv.

Cargas: 100 % (peor caso), 70 %, 50 % y la carga media del Excel (LTE 46.6 %, NR 2.5 %, hoja Capacidad).
Umbrales: -6.7 dB es la referencia habitual de la literatura para el CQI 1 (QPSK, tasa 78/1024; TS 36.213 Tabla
7.2.3-1 y TS 38.214 Tabla 5.2.2.1-2). El valor en dB NO es normativo (depende del receptor): se declara como
SUPUESTO y debe verificarse antes de citarlo. Los demas umbrales (-3, 0, 3, 6, 10 dB) son puntos de referencia.
La consigna no fija un umbral de SINR; el criterio de diseno se elige a la vista de esta tabla y se declara como supuesto.
"""
import os, sys, subprocess
import pandas as pd

if len(sys.argv) < 2:
    sys.exit("Uso: python 37_sinr_criterio.py LTE|NR")
TECH = sys.argv[1].upper()
AQUI = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get("PIURA_DATOS", os.path.join(os.environ.get("PIURA_BASE", AQUI), "datos"))
MOTOR = os.path.join(AQUI, "23_rsrp.py")
CARGAS = [("100 %", "1.0"), ("70 %", "0.7"), ("50 %", "0.5"),
          ("Excel (%s)" % ("46.6 %" if TECH == "LTE" else "2.5 %"), "0.466" if TECH == "LTE" else "0.025")]

tabla = {}
for nom, carga in CARGAS:
    env = dict(os.environ, GUARDAR="0", PIURA_DATOS=D, LOAD=carga)
    out = subprocess.run([sys.executable, MOTOR, TECH], env=env, capture_output=True, text=True).stdout
    ln = [l for l in out.splitlines() if l.startswith("SINRUMB|")]
    if not ln:
        sys.exit("23_rsrp.py no devolvio SINRUMB (aplicaste aplicar_parche_sinr.py?):\n" + out[-1500:])
    tabla[nom] = {float(p.split(":")[0]): float(p.split(":")[1]) for p in ln[0].split("|")[1:]}
    print("carga %-12s listo" % nom)

df = pd.DataFrame(tabla)
df.index.name = "SINR >= (dB)"
print("\n%% del area de diseno con SINR >= umbral, %s (diseno optimizado, sin O2I; meta de referencia 95 %%)" % TECH)
print(df.round(2).to_string())
df.round(2).to_csv(os.path.join(D, "sinr_criterio_%s.csv" % TECH))
print("\nGuardado: sinr_criterio_%s.csv" % TECH)
