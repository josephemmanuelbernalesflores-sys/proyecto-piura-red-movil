"""29_sensibilidad.py LTE|NR
Sensibilidad de la cobertura de area (metrica 2) sobre el diseno optimizado actual (sectores_<TECH>.csv):
altura de antena (25 vs 30 m, TR 38.901 usa 25 m por defecto), sigma de sombra (6 vs 8 dB), vegetacion y potencia.
No guarda .tif. Escribe sensibilidad_<TECH>.csv."""
import os, sys, subprocess, time
import pandas as pd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
if len(sys.argv) < 2: sys.exit("Uso: python 29_sensibilidad.py LTE|NR")
TECH = sys.argv[1].upper()
D = os.environ.get("PIURA_DATOS", _DATOS)
MOTOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "23_rsrp.py")
ESC = [("Diseno actual (hBS 30 m, sigma 8 dB, foliage 1 dB)", {}),
       ("hBS = 25 m (valor por defecto TR 38.901)", {"HBS_OVR": "25"}),
       ("sigma = 6 dB (UMa NLOS, TR 38.901)", {"SIGMA_OVR": "6"}),
       ("hBS = 25 m y sigma = 6 dB (todo por defecto 3GPP)", {"HBS_OVR": "25", "SIGMA_OVR": "6"}),
       ("sigma = 10 dB (conservador)", {"SIGMA_OVR": "10"}),
       ("Foliage 3 dB", {"FOLIAGE_OVR": "3"}),
       ("Potencia -3 dB en todos los sectores", {"DPTX_Z1": "-3", "DPTX_RESTO": "-3"}),
       ("Sin los +3 dB de Z1 (potencia Z1 -3 dB respecto al actual)", {"DPTX_Z1": "-3"}),
       ("Perdida adicional por clutter (arbolado 3, arbustos 1, cultivo 1 dB; SUPUESTO)", {"CLUTTER": "1"}),
       ("SINR con la carga media del Excel (LTE 46.6 %, NR 2.5 %)", {"LOAD": "0.466" if TECH == "LTE" else "0.025"})]
cols = ["m1", "m2", "m3", "rsrp_p5", "sinr_p5", "sinr_p50", "z1", "z2", "z3"]
filas = []
for nom, extra in ESC:
    env = dict(os.environ, GUARDAR="0", PIURA_DATOS=D, **extra)
    out = subprocess.run([sys.executable, MOTOR, TECH], env=env, capture_output=True, text=True).stdout
    ln = [l for l in out.splitlines() if l.startswith("RESUMEN|")]
    if not ln: sys.exit("El motor no devolvio RESUMEN:\n" + out[-1500:])
    v = [float(x) for x in ln[0].split("|")[7:]]
    d = dict(zip(cols, v)); d["escenario"] = nom; filas.append(d)
    print("%-62s m2 %.2f %% | Z1 %.1f %% | SINR p5 %.1f dB" % (nom, d["m2"], d["z1"], d["sinr_p5"]))
pd.DataFrame(filas)[["escenario"] + cols].round(2).to_csv(os.path.join(D, "sensibilidad_%s.csv" % TECH), index=False)
print("Guardado sensibilidad_%s.csv" % TECH)