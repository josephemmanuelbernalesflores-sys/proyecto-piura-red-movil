"""34_anexo_latex.py  -- se ejecuta en VS Code (terminal), carpeta E:\\proyecto_piura.
Lee datos\\exportacion\\LTE_transmisores.csv y NR_transmisores.csv (los crea 33_exportar_datos.py)
y escribe informe\\anexo_LTE.tex y informe\\anexo_NR.tex: tablas LaTeX (muestra de N sitios repartidos en la zona de diseno)
para el Anexo B del informe. No modifica nada existente. Uso:  python .\\34_anexo_latex.py   (opcional: N sitios = 8)"""
import os, sys
import numpy as np, pandas as pd
import os as _os
_BASE = _os.environ.get("PIURA_BASE", _os.path.dirname(_os.path.abspath(__file__)))
_DATOS = _os.environ.get("PIURA_DATOS", _os.path.join(_BASE, "datos"))
D = os.environ.get("PIURA_DATOS", _DATOS)
OUT = os.environ.get("PIURA_INFORME", _os.path.join(_BASE, "informe"))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8
os.makedirs(OUT, exist_ok=True)
def esc(x):
    return str(x).replace("\\", "/").replace("_", r"\_").replace("%", r"\%").replace("&", r"\&").replace("#", r"\#")
def num(v, nd):
    try:
        return ("%." + str(nd) + "f") % float(v)
    except Exception:
        return "--"
def ent(v):
    try:
        return "%d" % int(round(float(v)))
    except Exception:
        return "--"
for tech, nombre in (("LTE", "LTE 1800 MHz"), ("NR", "NR 3.5 GHz")):
    f = os.path.join(D, "exportacion", "%s_transmisores.csv" % tech)
    if not os.path.exists(f):
        print("falta", f, "-> ejecuta antes 33_exportar_datos.py"); continue
    t = pd.read_csv(f)
    falt = [c for c in ("nombre_sitio", "sector", "x_utm", "y_utm", "azimut_deg", "PCI") if c not in t.columns]
    if falt:
        print(tech, "faltan columnas:", falt, "| columnas disponibles:", list(t.columns)); continue
    if "zona" in t.columns:
        z = pd.to_numeric(t["zona"], errors="coerce")
        d = t[z.isin([1, 2, 3])] if z.notna().any() else t
        if len(d) == 0: d = t
    else:
        d = t
    sitios = list(dict.fromkeys(d["nombre_sitio"]))
    idx = np.unique(np.linspace(0, len(sitios) - 1, min(N, len(sitios))).round().astype(int))
    elegidos = [sitios[i] for i in idx]
    m = d[d["nombre_sitio"].isin(elegidos)].sort_values(["nombre_sitio", "sector"])
    tilt = "tilt_total_deg" if "tilt_total_deg" in m.columns else ("tilt_elec_deg" if "tilt_elec_deg" in m.columns else None)
    prach = "PRACH_raiz_logica" if "PRACH_raiz_logica" in m.columns else None
    L = []
    L.append(r"\begingroup\scriptsize\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.0}")
    L.append(r"\begin{longtable}{@{}lcrrrrrrrr@{}}")
    L.append(r"\caption{Parámetros de ingeniería de sitios %s (muestra de %d sitios de la zona de diseño).}\label{tab:anexo%s}\\" % (nombre, len(elegidos), tech))
    cab = r"\toprule \rowcolor{azul}\cab{Sitio} & \cab{Sec.} & \cab{X (m)} & \cab{Y (m)} & \cab{Azim. (°)} & \cab{Tilt (°)} & \cab{PCI} & \cab{PRACH} & \cab{TA} & \cab{TAC} \\ \midrule"
    L.append(cab + r"\endfirsthead"); L.append(cab + r"\endhead"); L.append(r"\bottomrule\endfoot")
    for _, r in m.iterrows():
        L.append("%s & %s & %s & %s & %s & %s & %s & %s & %s & %s \\\\" % (
            esc(r["nombre_sitio"]), ent(r["sector"]), ent(r["x_utm"]), ent(r["y_utm"]), num(r["azimut_deg"], 1),
            num(r[tilt], 1) if tilt else "--", ent(r["PCI"]), ent(r[prach]) if prach else "--",
            ent(r["TA"]) if "TA" in m.columns else "--", ent(r["TAC"]) if "TAC" in m.columns else "--"))
    L.append(r"\end{longtable}\endgroup")
    L.append(r"{\footnotesize\textit{Nota.} Elaboración propia. PRACH: índice lógico de la raíz de Zadoff--Chu. Coordenadas UTM 17S (EPSG:32717).\par}\vspace{6pt}")
    with open(os.path.join(OUT, "anexo_%s.tex" % tech), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("%s: %d sitios, %d sectores -> %s" % (tech, len(elegidos), len(m), os.path.join(OUT, "anexo_%s.tex" % tech)))
