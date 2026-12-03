"""Script maestro: ejecuta la simulación en el orden documentado en el README.

Uso (desde la carpeta del repositorio, con el entorno virtual activo):
    python run_all.py --lista            muestra los pasos sin ejecutar
    python run_all.py --sim              23-26 para LTE y NR (RSRP, mapas, RSRQ/throughput, plan de radio)
    python run_all.py --opt              27 (optimización por etapas) y repite --sim
    python run_all.py --informes         28, 29, 30, 35, 36 y 37 para LTE y NR
    python run_all.py --todo             --opt + --informes

Informes: 28 comparación antes/después, 29 sensibilidad, 30 cobertura por rangos, 35 cobertura entre nodos,
36 cobertura O2I por zona, 37 criterio de SINR a distintas cargas.

Fuera del flujo automático:
    38_reserva_robustez.py TECH N        agrega N sitios de reserva y reescribe sitios y sectores. Tras ejecutarlo:
                                         borrar datos/sectores_<TECH>_base.csv y correr 22_azimut_tilt.py, 27_optimizar.py,
                                         run_all.py --sim y 29_sensibilidad.py para esa tecnología.
    31_qgis_proyecto.py                  se ejecuta en la consola de Python de QGIS (ver README).

Requisitos: los rasters (.tif) ya generados con los scripts 01-22 (ver README).
Variables de entorno opcionales: PIURA_BASE (carpeta del proyecto) y PIURA_DATOS (carpeta datos).
"""
import argparse, os, subprocess, sys, time

AQUI = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("PIURA_BASE", AQUI)
os.environ.setdefault("PIURA_DATOS", os.path.join(AQUI, "datos"))
TECHS = ["LTE", "NR"]

SIM = ["23_rsrp.py", "24_mapas.py", "25_rsrq_thr.py", "26_parametros_radio.py"]
OPT = ["27_optimizar.py"]
INFORMES = ["28_comparar.py", "29_sensibilidad.py", "30_informe_cobertura.py", "35_cobertura_entre_nodos.py",
            "36_o2i_zonas.py", "37_sinr_criterio.py"]


def pasos(args):
    lista = []
    if args.sim or args.opt or args.todo:
        lista += [(s, t) for t in TECHS for s in SIM]
    if args.opt or args.todo:
        lista += [(s, t) for t in TECHS for s in OPT]
        lista += [(s, t) for t in TECHS for s in SIM]   # repetir 23-26 con el resultado de la optimización
    if args.informes or args.todo:
        lista += [(s, t) for t in TECHS for s in INFORMES]
    return lista


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("sim", "opt", "informes", "todo", "lista"):
        p.add_argument("--" + k, action="store_true")
    args = p.parse_args()
    lista = pasos(args)
    if not lista:
        p.print_help()
        return 0
    for i, (script, tech) in enumerate(lista, 1):
        print("[%d/%d] python %s %s" % (i, len(lista), script, tech), flush=True)
        if args.lista:
            continue
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(AQUI, script), tech], cwd=AQUI)
        if r.returncode != 0:
            print("FALLO en %s %s (código %d). Se detiene." % (script, tech, r.returncode))
            return r.returncode
        print("   listo en %.0f s" % (time.time() - t0), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
