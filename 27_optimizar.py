"""27_optimizar.py LTE|NR
Optimizacion por etapas (busqueda greedy, una variable a la vez) usando 23_rsrp.py como motor.
Etapas: (1) tilt en Z1, (2) tilt resto, (3) rotacion de azimut global, (4) potencia en Z1.
Objetivo: maximizar la cobertura de AREA con sombra (metrica 2). Desempate: SINR p5.
Guarda: optimizacion_<TECH>.csv (todos los escenarios), sectores_<TECH>_base.csv (copia del diseno inicial),
        sectores_<TECH>.csv (optimizado; columnas azimut/tilt/ptx_dbm) y tifs *_base.tif del caso inicial.
Despues de este script hay que volver a correr 23, 24, 25 y 26."""
import os, sys, subprocess, shutil, csv, time
import pandas as pd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
if len(sys.argv) < 2:
    sys.exit("Uso: python 27_optimizar.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
AQUI = os.path.dirname(os.path.abspath(__file__))
MOTOR = os.path.join(AQUI, "23_rsrp.py")
base_csv = os.path.join(D, "sectores_%s_base.csv" % TECH)
act_csv = os.path.join(D, "sectores_%s.csv" % TECH)
if not os.path.exists(base_csv):
    shutil.copy(act_csv, base_csv)        # primera vez: guarda el diseno inicial
    print("Copia del diseno inicial: %s" % base_csv)
cols = ["tech", "rot", "dt_z1", "dt_resto", "dp_z1", "dp_resto", "m1", "m2", "m3", "rsrp_p5", "sinr_p5", "sinr_p50", "z1", "z2", "z3"]
log = []

def correr(rot=0, dz1=0, dr=0, dp1=0, dpr=0, guardar=False):
    env = dict(os.environ, ROT_AZ=str(rot), DTILT_Z1=str(dz1), DTILT_RESTO=str(dr), DPTX_Z1=str(dp1), DPTX_RESTO=str(dpr),
               GUARDAR="1" if guardar else "0", SEC_CSV=os.path.basename(base_csv), PIURA_DATOS=D)
    out = subprocess.run([sys.executable, MOTOR, TECH], env=env, capture_output=True, text=True).stdout
    for ln in out.splitlines():
        if ln.startswith("RESUMEN|"):
            v = ln.split("|")[1:]
            d = dict(zip(cols, [v[0]] + [float(x) for x in v[1:]]))
            log.append(d)
            print("  rot %4g | tiltZ1 %+g | tilt resto %+g | dP Z1 %+g -> m2 %.2f %% | SINR p5 %.1f | Z1 %.1f %%" % (rot, dz1, dr, dp1, d["m2"], d["sinr_p5"], d["z1"]))
            return d
    sys.exit("El motor no devolvio RESUMEN. Salida:\n" + out[-1500:])

def mejor(cands):
    return max(cands, key=lambda d: (round(d["m2"], 2), d["sinr_p5"]))

t0 = time.time()
cur = dict(rot=0, dz1=0, dr=0, dp1=0)
print("Escenario base (se guardan los .tif del diseno inicial como *_base.tif)"); base = correr(**cur, guardar=True)
for n in ("rsrp", "sinr", "servidor"):
    shutil.copy(os.path.join(D, "%s_%s.tif" % (n, TECH)), os.path.join(D, "%s_%s_base.tif" % (n, TECH)))
res = base
print("Etapa 1: tilt en Z1")
c = [correr(**dict(cur, dz1=v)) if v else base for v in (-4, -2, 0, 2)]
res = mejor(c); cur["dz1"] = res["dt_z1"]
print("Etapa 2: tilt en el resto")
c = [correr(**dict(cur, dr=v)) if v != cur["dr"] else res for v in (-2, -1, 0, 1, 2)]
res = mejor(c); cur["dr"] = res["dt_resto"]
print("Etapa 3: rotacion de azimut")
c = [correr(**dict(cur, rot=v)) if v != cur["rot"] else res for v in (0, 15, 30, 45, 60)]
res = mejor(c); cur["rot"] = res["rot"]
print("Etapa 4: potencia en Z1 (SUPUESTO: se permite hasta +3 dB sobre el Excel)")
c = [correr(**dict(cur, dp1=v)) if v != cur["dp1"] else res for v in (0, 1, 2, 3)]
res = mejor(c); cur["dp1"] = res["dp_z1"]

pd.DataFrame(log, columns=cols).to_csv(os.path.join(D, "optimizacion_%s.csv" % TECH), index=False)
print("\nMEJOR: rotacion %g | tilt Z1 %+g | tilt resto %+g | potencia Z1 %+g dB" % (cur["rot"], cur["dz1"], cur["dr"], cur["dp1"]))
print("ANTES : m2 %.2f %% | SINR p5 %.1f | Z1 %.1f %%" % (base["m2"], base["sinr_p5"], base["z1"]))
print("DESPUES: m2 %.2f %% | SINR p5 %.1f | Z1 %.1f %%" % (res["m2"], res["sinr_p5"], res["z1"]))

# escribe el CSV optimizado
sec = pd.read_csv(base_csv)
z1 = sec["zona"] == 1
sec["azimut_deg"] = (sec["azimut_deg"] + cur["rot"]) % 360
sec["tilt_elec_deg"] = (sec["tilt_elec_deg"] + z1.map({True: cur["dz1"], False: cur["dr"]})).clip(0, 15)
if "ptx_dbm" not in sec.columns:
    sec["ptx_dbm"] = {"LTE": 46.0, "NR": 53.0}[TECH]
sec["ptx_dbm"] = sec["ptx_dbm"] + z1.map({True: cur["dp1"], False: 0.0})
sec.to_csv(act_csv, index=False)
print("Escrito %s con el diseno optimizado (el inicial queda en %s). Total %.0f min" % (act_csv, base_csv, (time.time() - t0) / 60))
print("Ahora corre: 23_rsrp.py, 24_mapas.py, 25_rsrq_thr.py y 26_parametros_radio.py")