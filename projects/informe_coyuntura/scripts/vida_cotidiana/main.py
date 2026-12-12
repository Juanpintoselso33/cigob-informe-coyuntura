"""
Monitor Cinturón Vida Cotidiana — CIGOB
Colecta todos los indicadores automatizables y guarda en data/.

Uso:
    python main.py              # Corre todos los collectors
    python main.py --check      # Solo muestra estado de fuentes manuales
    python main.py --search IPC # Busca series en catálogo INDEC
"""
import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")

DATA_DIR = Path(__file__).parent / "data"
# Tope de los colectores de consumo (ADR-0447): hoy tardan ~65 s; vida_main tiene 10 min.
TOPE_CONSUMO_S = 240


def guardar(resultados: dict) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    path = DATA_DIR / f"vida_cotidiana_{ts}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2, default=str)
    logger.info("Guardado en: %s", path)
    return path


def imprimir_resumen(resultados: dict) -> None:
    print("\n" + "=" * 60)
    print("  MONITOR VIDA COTIDIANA — CIGOB")
    print(f"  Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    for fuente, datos in resultados.items():
        if fuente == "metadata" or not datos:
            continue
        print(f"\n  [{fuente.upper()}]")
        # Algunos colectores (ej. `consumo_carnes`) devuelven UN registro
        # plano —{mes, total, vacuna, aviar, porcina, variaciones}— en vez de
        # un dict de indicadores {nombre: {valor, fecha, ...}}. Sin este
        # chequeo, el resumen iteraba ese registro como si cada campo fuera
        # un indicador: casi todos son escalares (se descartaban en
        # `isinstance(vals, dict)`) y sólo `variaciones` es un dict, así que
        # el resumen imprimía "variaciones: None []" con datos frescos y
        # válidos adentro — un bug de este print, no del colector.
        if not any(isinstance(v, dict) and "valor" in v for v in datos.values()):
            for campo, valor in datos.items():
                print(f"    {campo}: {valor}")
            continue
        for indicador, vals in datos.items():
            if not isinstance(vals, dict):
                continue
            valor = vals.get("valor")
            fecha = vals.get("fecha", "")
            var = vals.get("variacion_mensual_pct")
            # Fallbacks para estructuras no estandar
            if valor is None:
                for alt in ("anio", "total_hechos", "interes_relativo", "datasets_disponibles", "size_mb"):
                    if alt in vals:
                        valor = vals[alt]
                        break
            var_str = f" ({var:+.2f}% m/m)" if var is not None else ""
            print(f"    {indicador}: {valor}{var_str} [{fecha}]")

    print("\n" + "=" * 60 + "\n")


def _seguro(fn, nombre):
    """Corre un colector y devuelve None si falla, en vez de tumbar la corrida.

    El resto de las fuentes de este cinturón no tienen por qué caerse porque
    una cambió de formato: el pipeline ya sabe publicar con lo que hay y marcar
    lo que falta (exit code 1 = mixto fresco/cache)."""
    try:
        return fn()
    except Exception as e:
        logger.error("colector %s falló: %s", nombre, e)
        return None


def run_all() -> dict:
    from collectors.indec_series import fetch_indec
    from collectors.bcra import fetch_bcra
    from collectors.utdt_icc import fetch_icc
    from collectors.motorizacion import fetch_motorizacion
    from collectors.indec_supermercados import fetch_consumo_supermercados
    from collectors.ciccra import fetch_ciccra
    from collectors.consumo_carnes import fetch_consumo_carnes
    from collectors.srt_empleadores import fetch_empleadores_pyme
    from collectors.trabajo_independiente import fetch_trabajo_independiente
    from collectors.iiep_tarifas import fetch_iiep_tarifas

    def _consumo_indices():
        from collectors.consumo_indices import fetch_consumo_indices
        return fetch_consumo_indices()

    def _empleadores_sin_serie():
        """La card sólo necesita el último mes. La serie completa (359
        puntos) la baja `descargar_series.py` del mismo colector, así que
        guardarla acá la duplicaría en un archivo versionado."""
        d = fetch_empleadores_pyme()
        return {k: v for k, v in d.items() if not k.startswith('serie_')}

    def _independiente_sin_serie():
        d = fetch_trabajo_independiente()
        return {k: v for k, v in d.items() if k != 'serie'}

    def _motorizacion_sin_series():
        """Mismo criterio que los dos de arriba: la card sólo necesita el
        último mes y la composición, y las tres series completas las baja
        `descargar_series.py` del mismo colector."""
        d = fetch_motorizacion()
        return {k: v for k, v in d.items() if not k.startswith('serie')}

    def _supermercados_sin_serie():
        """Mismo criterio: la card es el último punto y la serie completa
        la baja `descargar_series.py` del mismo colector."""
        d = fetch_consumo_supermercados()
        return {k: v for k, v in d.items() if k != 'serie'}
    from collectors.snic import fetch_snic
    from collectors.salud import fetch_salud
    from collectors.trends import fetch_trends
    from collectors.utdt_nowcast_pobreza import fetch_nowcast_pobreza
    from collectors.alquiler_udesa import fetch_alquiler_udesa
    from collectors.padron_arca import fetch_padron_arca

    def _consumo_hogares():
        """Las tres familias de colectores de consumo (ADR-0447). Ninguna puede
        tumbar la corrida: el dato no puntúa. Corren en un hilo con tope de
        tiempo: si la red se cuelga, la corrida sigue sin ellas en vez de que el
        workflow mate main.py y se pierda todo el cinturón."""
        import threading
        out = {}
        hilo = threading.Thread(target=_consumo_sin_tope, args=(out,), daemon=True)
        hilo.start()
        hilo.join(TOPE_CONSUMO_S)
        if hilo.is_alive():
            logger.error("consumo_hogares: pasó el tope de %d s; sigo sin esperar", TOPE_CONSUMO_S)
            return dict(out)
        return out

    def _consumo_sin_tope(out):
        for modulo, funcion in (("consumo_api", "fetch_consumo_api"),
                                ("consumo_archivos", "fetch_consumo_archivos"),
                                ("consumo_informes", "fetch_consumo_informes")):
            def _correr(modulo=modulo, funcion=funcion):
                import importlib
                return getattr(importlib.import_module(f"collectors.{modulo}"), funcion)()
            out.update(_seguro(_correr, modulo) or {})
        return out

    logger.info("Iniciando recolección — 15 fuentes...")

    fuentes_automatizadas = [
        "indec_series (IPC, CBT, salarios, empleo, RIPTE, ISAC, EMAE, IPI, faena, acero)",
        "bcra (creditos privados, tarjeta, personales, hipotecarios, BADLAR)",
        "utdt_icc (Indice de Confianza del Consumidor)",
        "dnrpa (motorizacion total: inscripciones iniciales de automotores y "
        "motovehiculos por jurisdiccion)",
        "indec_supermercados (ventas a precios constantes, serie desestacionalizada)",
        "ciccra (consumo carne vacuna per capita — PDF mensual)",
        "consumo_carnes (total vacuna+aviar+porcina per capita — tablero SAGYP)",
        "srt (empleadores con cobertura de ART por tamano de nomina)",
        "sipa (autonomos y monotributo sobre el empleo registrado)",
        "iiep_uba_conicet (canasta de luz, gas, agua y transporte del AMBA / RIPTE)",
        "snic (estadisticas criminales nacionales + CABA)",
        "salud (datasets DEIS/SNVS via datos.salud.gob.ar CKAN)",
        "trends (interes Google: inflacion, precios, dolar, empleo, inseguridad, corrupcion)",
    ]

    resultados = {
        "metadata": {
            "timestamp": datetime.now().isoformat(),
            "fuentes_automatizadas": fuentes_automatizadas,
        },
        "indec":  fetch_indec(),
        "bcra":   fetch_bcra(),
        "utdt":   fetch_icc(),
        "pobreza": fetch_nowcast_pobreza(),
        # ADR-0389: empleadores inscriptos en ARCA. Dato complementario de
        # ocupacion_eph que NO puntúa: anota el mes en data/vida/arca_empleadores.json
        # y, si la red falla, sigue con lo guardado.
        "padron_arca": _seguro(fetch_padron_arca, "padron_arca"),
        # ADR-0386: alquiler de UdeSA - Mercado Libre. CARGA MANUAL mensual
        # (data/vida/alquiler_udesa.json); acá sólo se lee y se deflacta. Falla
        # suave: sin IPC o sin carga queda None y lo repara el carry-forward.
        "alquiler_udesa": _seguro(fetch_alquiler_udesa, "alquiler_udesa"),
        # ADR-0224: autos + motos per cápita, que es lo que puntúa. Las dos
        # patas siguen viajando adentro para la matriz A×B que explica el
        # color. Falla suave: el recurso del catálogo de la DNRPA se descubre
        # por nombre y el colector levanta excepción ante cualquier cambio de
        # forma — que reviente no puede tumbar al resto del cinturón.
        "motorizacion": _seguro(_motorizacion_sin_series, "motorizacion"),
        # Ventas en supermercados a precios constantes (ADR-0225). Falla
        # suave por consistencia con el resto, pero conviene saber qué
        # significa acá: el colector revienta si la serie no trae los tres
        # meses de la base 4T-2023, y sin base el componente mediría contra
        # otra cosa. Que quede en None y lo repare el carry-forward es
        # preferible a publicar un índice rebaseado contra vaya a saber qué.
        "indec_supermercados": _seguro(_supermercados_sin_serie, "indec_supermercados"),
        "ciccra": fetch_ciccra(),
        # Componentes B y C de la ficha de proteína animal: sin el total, una
        # caída de la vacuna se lee como empobrecimiento cuando puede ser
        # sustitución hacia pollo o cerdo. Falla suave: si el PDF de SAGYP
        # cambia de forma, el parser levanta y este colector queda en None
        # sin tumbar al resto del cinturón.
        "consumo_carnes": _seguro(fetch_consumo_carnes, "consumo_carnes"),
        # Cierre neto de PyMEs (ADR-0218): cuando una PyME cierra o despide a
        # toda su nomina, el contrato con la ART se rescinde casi en el acto.
        # Falla suave como el de carnes: el XLSX de la SRT es pesado y su
        # formato puede cambiar; que se caiga no puede tumbar al cinturon.
        "empleadores_pyme": _seguro(_empleadores_sin_serie, "empleadores_pyme"),
        # La contracara del cierre de PyMEs (ADR-0219): si las empresas que
        # cierran reaparecen como gente facturando por su cuenta, es
        # reconfiguracion; si no reaparecen, es destruccion.
        "trabajo_independiente": _seguro(_independiente_sin_serie, "trabajo_independiente"),
        "iiep_tarifas": _seguro(fetch_iiep_tarifas, "iiep_tarifas"),
        # ADR-0447: series de consumo de los hogares (luz, gas, combustibles,
        # garrafa, SUBE, consumo masivo…) que se guardan en data/vida/consumo/
        # y NO se publican ni puntúan. Cada fuente falla suave por separado y
        # acá sólo viaja el último período de cada una, no las series.
        "consumo_hogares": _consumo_hogares(),
        # ADR-0448: nafta y luz por habitante, que SÍ puntúan en «Consumo». Se
        # arman con lo que `consumo_hogares` acaba de guardar, así que va
        # después. Cada una falla suave por su cuenta (queda un "error").
        "consumo_indices": _seguro(_consumo_indices, "consumo_indices"),
        "snic":   fetch_snic(),
        "salud":  fetch_salud(),
        "trends": fetch_trends(),
    }

    imprimir_resumen(resultados)
    path = guardar(resultados)
    print(f"Datos guardados: {path}\n")
    return resultados


def main():
    parser = argparse.ArgumentParser(description="Monitor Vida Cotidiana CIGOB")
    parser.add_argument("--check", action="store_true", help="Muestra estado de fuentes manuales")
    parser.add_argument("--search", type=str, help="Busca una serie en el catálogo INDEC")
    args = parser.parse_args()

    if args.check:
        from collectors.manual import get_estado_fuentes
        get_estado_fuentes()
        return

    if args.search:
        from collectors.indec_series import search_serie
        resultados = search_serie(args.search, limit=10)
        print(f"\nSeries encontradas para '{args.search}':\n")
        for s in resultados:
            print(f"  ID: {s['id']}")
            print(f"     {s['description']} [{s['frequency']}]\n")
        return

    run_all()


if __name__ == "__main__":
    main()
