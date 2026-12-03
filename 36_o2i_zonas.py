"""36_o2i_zonas.py LTE|NR
Cobertura EXTERIOR e INTERIOR (O2I) en las tres zonas, sobre el diseno optimizado actual (sectores_<TECH>.csv).
Requiere el parche de 23_rsrp.py (aplicar_parche_o2i.py). No guarda .tif.

Metrica: cobertura de area con sombra log-normal, RSRP >= -105 dBm (metrica 2 de 23_rsrp.py).
Escenarios: exterior | interior de baja perdida | interior de alta perdida (valores de la hoja LinkBudget_*).
Cobertura combinada por zona = (1 - f_int) * exterior + f_int * interior_baja_perdida.
f_int = fraccion de usuarios en interior por zona: SUPUESTO declarado (sin fuente verificada), por defecto 0.70 en
las tres zonas. Se cambia con la variable F_INT="f1,f2,f3". Ademas se entrega un barrido de f_int de 0 a 1.
Salidas: o2i_zonas_<TECH>.csv y o2i_barrido_<TECH>.csv en la carpeta de datos.
"""
import os, sys, subprocess
import numpy as np
import pandas as pd

if len(sys.argv) < 2:
    sys.exit("Uso: python 36_o2i_zonas.py LTE|NR")
TECH = sys.argv[1].upper()
AQUI = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get("PIURA_DATOS", os.path.join(os.environ.get("PIURA_BASE", AQUI), "datos"))
MOTOR = os.path.join(AQUI, "23_rsrp.py")
F_INT = [float(x) for x in os.environ.get("F_INT", "0.7,0.7,0.7").split(",")]
if len(F_INT) != 3 or not all(0 <= f <= 1 for f in F_INT):
    sys.exit('F_INT debe tener 3 valores entre 0 y 1, por ejemplo F_INT="0.7,0.7,0.7"')
COLS = ["m1", "m2", "m3", "rsrp_p5", "sinr_p5", "sinr_p50", "z1", "z2", "z3"]
ESC = [("exterior", "exterior"), ("interior_baja", "interior"), ("interior_alta", "interior_alta")]


def pesos_zonas():
    """Fraccion del area de diseno que ocupa cada zona (a partir de los rasters)."""
    import rasterio
    with rasterio.open(os.path.join(D, "zonas_auto_25.tif")) as s:
        zon = s.read(1)
    with rasterio.open(os.path.join(D, "mascara_diseno_25.tif")) as s:
        msk = s.read(1) > 0
    px = np.array([np.sum(msk & (zon == z)) for z in (1, 2, 3)], float)
    return px / px.sum(), px


def correr(modo):
    env = dict(os.environ, GUARDAR="0", PIURA_DATOS=D, O2I_MODE=modo)
    out = subprocess.run([sys.executable, MOTOR, TECH], env=env, capture_output=True, text=True).stdout
    ln = [l for l in out.splitlines() if l.startswith("RESUMEN|")]
    if not ln:
        sys.exit("23_rsrp.py no devolvio RESUMEN (tiene el parche O2I?):\n" + out[-1500:])
    return dict(zip(COLS, [float(x) for x in ln[0].split("|")[7:]]))


w, px = pesos_zonas()
res = {}
for nombre, modo in ESC:
    res[nombre] = correr(modo)
    r = res[nombre]
    print("%-14s diseno %.2f %% | Z1 %.2f | Z2 %.2f | Z3 %.2f | SINR p5 %.1f dB" % (nombre, r["m2"], r["z1"], r["z2"], r["z3"], r["sinr_p5"]))

filas = []
for i, z in enumerate(("z1", "z2", "z3")):
    ext, ib, ia = res["exterior"][z], res["interior_baja"][z], res["interior_alta"][z]
    comb = (1 - F_INT[i]) * ext + F_INT[i] * ib
    filas.append(dict(zona="Z%d" % (i + 1), peso_area=round(w[i], 4), exterior=ext, interior_baja=ib, interior_alta=ia,
                      f_int=F_INT[i], combinada=round(comb, 2)))
tab = pd.DataFrame(filas)
tot = float(np.sum(w * tab["combinada"].values))
print("\nCobertura de area por zona (RSRP >= -105 dBm, con sombra), %s" % TECH)
print(tab.to_string(index=False))
print("Zona de diseno, combinada con f_int %s: %.2f %%  [meta 95 %%]" % (F_INT, tot))
tab.round(2).to_csv(os.path.join(D, "o2i_zonas_%s.csv" % TECH), index=False)

bar = []
for f in (0.0, 0.25, 0.5, 0.75, 1.0):
    v = {z: (1 - f) * res["exterior"][z] + f * res["interior_baja"][z] for z in ("z1", "z2", "z3")}
    bar.append(dict(f_int=f, z1=v["z1"], z2=v["z2"], z3=v["z3"], diseno=sum(w[i] * v[z] for i, z in enumerate(("z1", "z2", "z3")))))
bar = pd.DataFrame(bar).round(2)
print("\nBarrido de la fraccion de usuarios en interior (igual en las 3 zonas):")
print(bar.to_string(index=False))
bar.to_csv(os.path.join(D, "o2i_barrido_%s.csv" % TECH), index=False)
print("\nGuardados: o2i_zonas_%s.csv y o2i_barrido_%s.csv" % (TECH, TECH))
