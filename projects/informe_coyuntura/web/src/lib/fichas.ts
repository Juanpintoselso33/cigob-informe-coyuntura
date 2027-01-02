// ── Fichas metodológicas (/metodologia) ─────────────────────────────────────
// El estándar de documentación por indicador del informe. La estructura adapta
// tres referencias de la industria estadística:
//   · el template de metadatos de indicadores ODS (IAEG-SDGs, Naciones Unidas):
//     definición, fuentes, método de cómputo (4.c), limitaciones (4.b),
//     tratamiento de faltantes (4.g);
//   · la ficha metodológica de los institutos de estadística (DANE/INE);
//   · las "data pages" de Our World in Data (última actualización, linaje del
//     dato, "lo que hay que saber para leerlo").
// Para los índices compuestos (ITCM/ITCG/ITCIS) las secciones siguen el
// checklist del Handbook on Constructing Composite Indicators (OCDE/JRC, 2008).
//
// División del trabajo — cada dato vive en UNA sola fuente:
//   · qué mide / qué aporta            → descripciones.ts (compartido con el modal)
//   · fórmula de cómputo               → formulas.ts (compartido con el modal)
//   · valores, puntajes, pesos, bandas → informe.json (runtime: la app es la
//     fuente de verdad; la ficha se reconstruye con cada actualización diaria)
//   · serie histórica y cobertura      → series.json
//   · lo que NO existe en la app (fuente exacta, rezago, limitaciones,
//     faltantes, revisiones, changelog) → este archivo.
//
// Decisión editorial (06-jul-2026): las fichas públicas NO muestran números
// de ADR ni jerga interna — el registro de decisiones es interno; el
// changelog público lleva fecha y descripción en llano (coherente con el
// gate G6 del pipeline).

export interface CambioMetodologico {
  fecha: string;   // "2026-07-03" o "2026-06" si la precisión es mensual
  cambio: string;
  adr?: string;    // número(s) de ADR, separados por coma. Se guarda para la trazabilidad y NO se muestra (ADR-0340)
}

export interface FuenteFicha {
  organismo: string;    // quién produce el dato original
  operacion: string;    // la operación estadística / serie exacta
  serie?: string;       // identificador técnico de la serie (API)
  url?: string;         // página oficial de la fuente
  acceso: string;       // cómo lo obtiene el informe (automático/semiautomático/manual)
}

// Banda institucional tal como la publica el documento CIGOB, más los puntos
// ancla que usa el motor de interpolación para el ejemplo resuelto.
export interface AnclasFicha {
  bandas: { banda: string; puntaje: number }[];   // la tabla del documento
  puntos: [number, number][];                     // anclas [valor, puntaje], x ascendente
  unidadCorta: string;                            // "% mensual"
  sinEjemplo?: boolean;                           // el valor de la tarjeta NO es el insumo de la
                                                  // escala (ej. REM: puntúa el equivalente
                                                  // mensual, la tarjeta muestra el anual)
}

export interface FichaIndicador {
  tipo: "indicador";
  id: string;                       // clave técnica en informe.json / series.json
  cinturon: "macro" | "politica" | "vida_cotidiana" | "gestion";
  desde?: string;                   // primer mes (AAAA-MM) en que existe: una edición anterior
                                    // no la muestra, aunque se arme con este código (ADR-0459)
  rezago: string;                   // cuánto tarda la fuente en publicar
  fuente: FuenteFicha;
  transformaciones: string[];       // complemento en llano de la fórmula (ODS 4.c)
  anclas?: AnclasFicha;             // umbrales institucionales → puntaje (paramétricas por bandas)
  incidenciaTexto?: string[];       // cómo entra al índice/score cuando NO hay tabla de anclas
                                    // (componentes B100 de vida, fórmulas 0-10 de política/espíritu)
  dobleUso?: string;                // dónde más participa el dato dentro del sistema
  limitaciones: string[];           // ODS 4.b — declaradas, no escondidas
  faltantes: string;                // ODS 4.g
  revisiones: string;               // política de revisión (fuente y serie propia)
  cambios: CambioMetodologico[];
}

export interface FichaIndice {
  tipo: "indice";
  id: string;                       // "itcm" (clave del bloque en informe.json)
  sigla: string;
  nombreLargo: string;
  base100?: boolean;                // índice de seguimiento base 100 (índice de impacto social): sin techo,
                                    // tensión = 5 − (valor − 100) × 0,2
  cinturon: "macro" | "gestion" | "vida_cotidiana" | "politica";
  resumen: string;                  // qué es, para el encabezado
  // Secciones = pasos del checklist OCDE/JRC (2008). Los pasos 4 (análisis
  // multivariado) y 8 (vuelta a los datos) no tienen sección propia: su estado
  // se declara en "limitaciones".
  marcoConceptual: string[];        // paso 1
  seleccion: string[];              // paso 2 (la tabla de composición es runtime)
  tratamiento: string[];            // paso 3 (faltantes, overrides, provisorios)
  normalizacion: string[];          // paso 5 (anclas interpoladas)
  agregacion: { latex: string; leyenda: string; parrafos: string[] };  // paso 6
  robustez: string[];               // paso 7 (los números salen de informe.json)
  validacion: string[];             // paso 9
  comunicacion: string[];           // paso 10
  interpretacion: { rango: string; lectura: string }[];
  limitaciones: string[];
  cambios: CambioMetodologico[];
}

export type Ficha = FichaIndicador | FichaIndice;

// Ubica el valor entre las anclas para el ejemplo resuelto de la ficha.
// Devuelve el tramo [x0,y0]→[x1,y1] que lo contiene, o "plano" en los extremos.
export function tramoDeAnclas(puntos: [number, number][], v: number):
  | { plano: true; puntaje: number; borde: number }
  | { plano: false; x0: number; y0: number; x1: number; y1: number; puntaje: number } {
  if (v <= puntos[0][0]) return { plano: true, puntaje: puntos[0][1], borde: puntos[0][0] };
  const last = puntos[puntos.length - 1];
  if (v >= last[0]) return { plano: true, puntaje: last[1], borde: last[0] };
  for (let i = 0; i < puntos.length - 1; i++) {
    const [x0, y0] = puntos[i], [x1, y1] = puntos[i + 1];
    if (v >= x0 && v <= x1) {
      const p = y0 + ((v - x0) / (x1 - x0)) * (y1 - y0);
      return { plano: false, x0, y0, x1, y1, puntaje: Math.round(p * 10) / 10 };
    }
  }
  return { plano: true, puntaje: last[1], borde: last[0] };
}

export const FICHAS: Record<string, Ficha> = {

  // ═══════════════════════════════════════════════════════════════════════
  // Inflación mensual (IPC) — la ficha piloto del estándar
  // ═══════════════════════════════════════════════════════════════════════
  ipc_total: {
    tipo: "indicador",
    id: "ipc_total",
    cinturon: "macro",
    rezago: "El Instituto Nacional de Estadística y Censos (INDEC) difunde el índice de precios al consumidor (IPC) de cada mes a mediados del mes siguiente, según su calendario oficial. El informe lo incorpora en forma automática el mismo día de la publicación.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Índice de Precios al Consumidor (IPC) — cobertura nacional, nivel general, variación mensual",
      serie: "148.3_INIVELNAL_DICI_M_26 · API de Series de Tiempo de la República Argentina (datos.gob.ar)",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-31",
      acceso: "Automático: el dato se extrae de la API pública y se publica sin intervención manual.",
    },
    transformaciones: [
      "Variación porcentual del índice de nivel general contra el mes anterior, tal como la publica el INDEC.",
      "No se aplican ajustes propios: ni desestacionalización, ni promedios, ni recortes.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 0,5", puntaje: 100 },
        { banda: "0,5 – 1,5", puntaje: 75 },
        { banda: "1,5 – 2,5", puntaje: 50 },
        { banda: "2,5 – 3,5", puntaje: 25 },
        { banda: "> 3,5", puntaje: 10 },
      ],
      puntos: [[0.5, 100], [1, 60], [2, 40], [3, 20], [3.5, 10]],
      unidadCorta: "% mensual",
    },
    dobleUso: "El IPC participa además como deflactor de otros tres indicadores del índice (la recaudación real, el crédito privado real y la tasa real de la capacidad prestable) y de la brecha de crecimiento real entre agregados monetarios, que se sigue calculando fuera del índice. Un error de medición de la fuente se propagaría a esos indicadores.",
    limitaciones: [
      "Mide el promedio nacional del nivel general: no distingue núcleo, regulados y estacionales, ni las diferencias regionales que el propio INDEC publica por separado.",
      "Llega con rezago: al momento de cada informe, el último dato disponible puede tener entre dos y seis semanas de antigüedad. Las expectativas del Relevamiento de Expectativas de Mercado (REM), dentro de la misma dimensión, cubren parcialmente ese hueco.",
      "La variación de un solo mes es sensible a factores puntuales (correcciones tarifarias, estacionalidad de rubros) que no permiten distinguir el dato suelto de la tendencia.",
      "El IPC es además el deflactor de otros tres indicadores del cinturón (recaudación, crédito y capacidad prestable): su peso real en el índice es mayor que su peso nominal, porque un error de medición se propagaría también a ellos. Se documenta como riesgo sistémico en la metodología general del índice.",
    ],
    faltantes: "Si al calcular el índice el dato del mes no está publicado, el indicador queda fuera de esa actualización y los pesos de su dimensión se renormalizan entre los presentes: la ausencia no puntúa ni a favor ni en contra.",
    revisiones: "El INDEC no revisa retroactivamente el IPC publicado: la serie de la fuente es definitiva. Del lado del informe, la serie se reconstruyó hacia atrás hasta julio de 2021 y todo cambio de método propio queda asentado en el historial de cambios (abajo).",
    cambios: [
      { fecha: "2026-11-12", cambio: "El semáforo pasa a cuatro tramos iguales y los puntajes de los cortes se mueven con él (75, 50 y 25 en vez de 60, 40 y 20). Los cortes de color no cambian: verde hasta 1 % mensual, amarillo hasta 2 %, naranja hasta 3 %.", adr: "0427" },
      { fecha: "2026-10-26", cambio: "La escala se ajusta a los cortes de color: verde hasta 1 % mensual, amarillo hasta 2 %, naranja hasta 3 % y rojo arriba (antes el verde llegaba hasta cerca de 2,8 %). Con 1,93 % el puntaje pasa de 76,4 a 41,4 y el indicador, de verde a amarillo.", adr: "0367" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Inflación del mes», sin sigla. No cambia el cálculo.", adr: "0366" },
      {
        fecha: "2026-06",
        cambio: "El indicador deja de promediarse directamente como tensión 0–10 y pasa a puntuar dentro del índice macroeconómico según los umbrales institucionales de la paramétrica CIGOB (documento de mayo de 2026).",
      },
      {
        fecha: "2026-07-03",
        cambio: "El puntaje escalonado por banda se reemplaza por interpolación lineal entre anclas: se eliminan los saltos de 15–25 puntos entre valores casi iguales a ambos lados de un umbral. Los umbrales institucionales no cambian.",
      },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // ITCM — ficha del índice compuesto, según el checklist OCDE/JRC (2008)
  // ═══════════════════════════════════════════════════════════════════════
  itcm: {
    tipo: "indice",
    id: "itcm",
    sigla: "ITCM",
    nombreLargo: "Índice de Tensión del Cinturón Macroeconómico",
    cinturon: "macro",
    resumen: "Mide la tensión del cinturón macroeconómico en una escala 0–100: 0 = cinturón severamente apretado (máxima tensión), 100 = aflojado. Parte de sus pesos y escalas vienen del documento institucional de CiGob y el resto es elaboración propia, documentada en cada ficha.",
    marcoConceptual: [
      "El informe lee la realidad como un sistema de cuatro cinturones que rodean al gobierno (Planificación Estratégica Situacional de Carlos Matus). El cinturón macroeconómico agrupa los indicadores del motor económico: precios, cuentas fiscales, sector externo, financiamiento, y actividad e inversión.",
      "El marco viene de un documento institucional: «Fórmula Paramétrica para la Evaluación del Estado de Tensión — Cinturón de la Macroeconomía» (Fundación CIGOB, mayo de 2026). De ahí salen las dimensiones de precios, cuentas fiscales, financiamiento y actividad y los umbrales de los indicadores originales. El resto es elaboración propia: el sector externo (que reúne el saldo comercial y el cruce del tipo de cambio real con los términos del intercambio; las reservas brutas, las netas y el cumplimiento de la meta del Fondo Monetario Internacional están en la estabilidad monetaria-inflacionaria), la fusión de actividad con inversión, el reparto de pesos entre dimensiones e indicadores nuevos, y las escalas de reservas netas, crédito privado, inversión física, términos del intercambio y costo del Tesoro, que se explican en la ficha de cada uno. Varias de esas escalas se calibraron contra el propio período del mandato: con los pesos de octubre de 2026 suman una parte considerable del índice (su peso se ve en la composición del índice). El índice no estima los parámetros a partir de los datos; mide, con las herramientas de robustez de abajo, cuánto dependen las conclusiones de esa elección.",
    ],
    seleccion: [
      "Criterio de selección: fuentes públicas oficiales (Instituto Nacional de Estadística y Censos [INDEC], Banco Central de la República Argentina [BCRA], Agencia de Recaudación y Control Aduanero [ARCA]), extracción automatizable y serie histórica reconstruible al inicio del mandato (diciembre de 2023), con tres excepciones: las reservas netas, porque el Banco Central retira las planillas viejas y la serie propia sólo llega hasta mediados de 2024; el desequilibrio monetario, que arranca en abril de 2025 con la apertura del cepo a personas humanas, y el cumplimiento de la meta de reservas del Fondo Monetario Internacional, que arranca en enero de 2026, con la primera meta cargada.",
      "Las variables nominales de seguimiento (préstamos y base monetaria nominales, tipo de cambio mayorista, tasa de plazos fijos mayoristas [BADLAR]) se extraen como insumo de cálculo pero no se publican como indicadores del cinturón: en un régimen de desinflación, su variación nominal confunde más de lo que informa. La tasa de plazo fijo mayorista entra al índice a través de la capacidad prestable; el crédito entra descontada la inflación.",
    ],
    tratamiento: [
      "Indicadores faltantes: los pesos se renormalizan entre los presentes, primero dentro de la dimensión y, si una dimensión queda vacía, entre dimensiones. Las ausencias no puntúan ni a favor ni en contra.",
      "Juicio experto: la paramétrica admite ajustes manuales por indicador, siempre con justificación escrita y fecha de vencimiento (un ajuste vencido se ignora solo). Existe además una regla automática para el saldo comercial: si el superávit se explica por contracción de importaciones y no por crecimiento exportador, el puntaje se rebaja con la justificación generada a partir de los números. Todo ajuste activo se publica junto al índice.",
      "Deflactores: los indicadores reales esperan el índice de precios al consumidor (IPC) cerrado. La recaudación real, por ejemplo, se computa como nivel real desestacionalizado (100 = promedio del cuarto trimestre de 2023) sobre meses con IPC publicado, para filtrar el calendario tributario.",
    ],
    normalizacion: [
      "Cada indicador, en su unidad original, se convierte a un puntaje 0–100 mediante sus umbrales —los del documento CIGOB para los indicadores originales, propios para los demás—, leídos como anclas de interpolación: cada banda finita ancla su puntaje en su punto medio, las bandas abiertas en su borde finito; entre anclas el puntaje es lineal y fuera de la primera y la última queda plano.",
      "Hasta julio de 2026 el puntaje era escalonado (toda la banda valía lo mismo). El análisis de sensibilidad midió que esos escalones aportaban el doble de incertidumbre que los pesos y creaban saltos de 15–25 puntos entre valores casi iguales; la interpolación los elimina sin tocar los umbrales institucionales.",
    ],
    agregacion: {
      latex: String.raw`\text{índice macroeconómico}=\sum_{\text{5 dimensiones}}\text{peso}_{\text{dim}}\times\Big(\sum_{\text{indicadores}}\text{peso}_{\text{interno}}\times\text{puntaje}_{0\text{–}100}\Big)\\ \text{salvo en el sector externo, donde el tipo de cambio real y los términos del intercambio se cruzan en una matriz en vez de promediarse}`,
      leyenda: "Promedio ponderado en dos niveles: primero dentro de cada dimensión (pesos internos), después entre dimensiones (pesos institucionales: estabilidad monetaria 31,44 %, cuentas fiscales 19,2 %, sector externo 15,8 %, financiamiento 10,56 % y actividad 23 %). La excepción es el cruce del tipo de cambio real con los términos del intercambio, dentro del sector externo: no promedia sus dos indicadores, los cruza en una matriz de cuatro esquinas.",
      parrafos: [
        "No hay pesos implícitos: la composición completa — dimensiones, pesos, puntajes del mes — se publica en la tabla de abajo y en la página del cinturón.",
        "La agregación es compensatoria: una dimensión buena puede tapar una mala. Por eso el índice incluye el flag de dimensión crítica: si una dimensión cae por debajo de su umbral crítico, se declara junto al valor publicado. La compensación se señaliza, no se corrige.",
        "Cada dimensión publica además su SERIE MENSUAL, y sale del mismo cálculo que el índice: es el promedio ponderado de sus indicadores, renormalizado por el peso que tiene dato ese mes, aplicado a la reconstrucción histórica. No es una cuenta aparte — es el paso intermedio del índice hecho visible. Sirve para distinguir dos situaciones que el valor agregado confunde: un índice quieto porque nada se mueve, y un índice quieto porque dos dimensiones se mueven en direcciones opuestas y se compensan.",
        "Esa serie hereda la procedencia de la reconstrucción, y conviene leerla con eso puesto: se calcula sin los ajustes del analista y llega hasta el último mes que supera el piso de cobertura y tiene datos en todas las dimensiones, que puede ser anterior al mes de la tarjeta. Un mes en el que ningún indicador de la dimensión tiene dato no deja punto: el hueco se publica como hueco, sin arrastre ni interpolación, y el panel declara desde qué mes arranca cada una.",
      ],
    },
    robustez: [
      "Análisis de sensibilidad Monte Carlo: el índice se recalcula en 1.000 escenarios perturbando los pesos ±20% y los insumos ±5% del rango entre anclas, re-puntuados por la escala interpolada. La banda donde cae el 90% de los escenarios (p05–p95) se publica junto al valor en cada edición.",
      "Se acompaña con un ejercicio que saca de a un componente por vez: cuánto se movería el índice si se quitara cada componente, para identificar cuál domina la lectura del mes.",
    ],
    validacion: [
      "El índice se reconstruye mes a mes desde diciembre de 2023 y se contrasta contra un ancla externa que nadie del proyecto controla: el Índice Líder de la Universidad Torcuato Di Tella, que resume la marcha de la actividad económica. Se espera correlación positiva — a menor tensión macroeconómica, más actividad.",
      "El ancla se eligió por un criterio explícito: que el co-movimiento aguante en los cambios mes a mes, y no sólo en el nivel. Es la prueba que no se puede satisfacer con la tendencia común del período, que en estos años arrastró a casi todas las series argentinas en la misma dirección. Ambas correlaciones (niveles y cambios mes a mes) se publican en la página del cinturón.",
      "Una salvedad que se publica junto al número: el orden temporal va al revés de lo que sugiere el nombre del índice externo — el ajuste mejora cuando se adelanta el índice macroeconómico y empeora cuando se adelanta el líder, así que sirve para validar el mismo mes y no como alerta temprana. El indicador integraba el cinturón de impacto social y se movió acá porque mide el ciclo de la actividad y no una condición de los hogares.",
      "La matriz de validación cruzada verifica además el poder discriminante: que cada índice del informe correlacione más con su ancla propia que con las ajenas (que el índice macroeconómico mida lo macroeconómico y no «el humor general»). La matriz completa, con sus límites declarados, se publica en la página del cinturón.",
    ],
    comunicacion: [
      "El color del cinturón sale del índice macroeconómico: verde con 75 o más, amarillo de 50 a menos de 75, naranja de 25 a menos de 50 y rojo por debajo de 25. Lo que tienen en común los cuatro cinturones son los cortes de tensión (2,5, 5 y 7,5 sobre 10: cuatro tramos iguales); el índice de impacto social está en base 100 y expresa esos mismos niveles con sus propios cortes (112,5, 100 y 87,5). La web lo muestra con el color y su palabra, sin número de tensión.",
      "Cada indicador del cinturón publica su propia ficha, su fórmula y su tensión equivalente — cómo se leería el cinturón si solo existiera ese indicador —, junto con los ajustes de analista activos, si los hay.",
    ],
    interpretacion: [
      { rango: "0 – 25", lectura: "Severamente apretado" },
      { rango: "25,1 – 50", lectura: "Apretado" },
      { rango: "50,1 – 75", lectura: "Moderadamente apretado" },
      { rango: "75,1 – 87,5", lectura: "Moderadamente aflojado" },
      { rango: "87,6 – 100", lectura: "Aflojado" },
    ],
    limitaciones: [
      "Los umbrales y pesos no se estiman: son el juicio del marco CIGOB y, donde el marco no llega, elaboración propia declarada en cada ficha. El Monte Carlo mide cuánto dependen las conclusiones de esa elección, pero no la sustituye.",
      "El estándar de la Organización para la Cooperación y el Desarrollo Económicos y el Centro Común de Investigación de la Comisión Europea prevé un análisis multivariado previo (paso 4: contrastar la estructura teórica con la correlación real entre los indicadores). Ese contraste está pendiente; la validación cruzada lo aproxima por el lado de las anclas externas.",
      "El costo del financiamiento del Tesoro satura: todo lo que pasa de 20 % real puntúa igual, así que el pico de la serie (33,8 % real en agosto de 2025) puntúa igual que uno de 21 %.",
      "La ventana de validación es corta — los meses del mandato en curso —, por lo que las correlaciones se leen como consistencia, no como prueba.",
      "No incluye el riesgo país ni los vencimientos de deuda en dólares: se decidió no sumarlos (reunión de octubre de 2026) para no duplicar la lectura de reservas y del costo del Tesoro. El resultado primario excluye los intereses de la deuda, así que un superávit primario puede convivir con un déficit financiero.",
      "Los indicadores no llegan todos con la misma demora: el índice de un mes combina datos de meses de referencia distintos (la actividad suele ir dos meses atrás; la inflación y las expectativas, uno). Cada tarjeta dice de qué mes es su dato; antes de atribuir un cambio del índice a la coyuntura del mes, conviene mirar qué indicador se actualizó.",
      "Riesgo sistémico del deflactor: el IPC no sólo es un indicador del índice, también convierte a términos reales la base imponible, el crédito privado, y la capacidad prestable. Una parte grande del índice depende de que la inflación esté bien medida (la inflación misma, la base imponible, la capacidad prestable y el crédito; sus pesos se ven en la composición del índice), y las expectativas alimentan además el costo del Tesoro. Un error del INDEC no movería una fuente sino varias a la vez. (El desequilibrio monetario también usa el IPC, pero compara dos series ya deflactadas y el deflactor se cancela, así que es inmune a ese error y no se cuenta acá.) No es corregible —no hay un deflactor mensual alternativo— pero implica que el índice tiene menos fuentes verdaderamente independientes de las que aparenta. El análisis de robustez lo tiene en cuenta: sortea un único error de inflación por escenario y lo propaga a los indicadores que lo heredan, en vez de tratar cada falla como si fuera de una fuente distinta.",
    ],
    cambios: [
      {
        fecha: "2026-06",
        cambio: "Entra en producción la paramétrica institucional (documento CIGOB de mayo de 2026): el cinturón deja el promedio simple de tensiones y pasa al índice macroeconómico de cuatro dimensiones ponderadas con umbrales por tabla.",
      },
      {
        fecha: "2026-06-28",
        cambio: "Se incorporan los agregados monetarios a la dimensión de estabilidad y el tipo de cambio real multilateral como quinta dimensión (competitividad externa).",
      },
      {
        fecha: "2026-06-30",
        cambio: "Capítulo inversión: inversión física y pagos de servicios digitales como sexta dimensión. La estructura de pesos queda 26 / 24 / 16 / 11 / 11 / 12 %.",
      },
      {
        fecha: "2026-07-03",
        cambio: "Revisión metodológica: puntaje interpolado entre anclas, flag de dimensión crítica, crédito privado real al índice y variables nominales fuera de la publicación. El valor publicado pasó de 51,7 a 54,7 por el cambio de método, sin cambiar de banda de lectura.",
      },
      {
        fecha: "2026-07-04",
        cambio: "La capacidad prestable se rediseña por comparación estandarizada contra su propia historia, recaudación como promedio móvil trimestral real y matriz de validación cruzada como tercer pilar de robustez.",
      },
      { fecha: "2026-07-18", cambio: "Entran el resultado primario del Estado nacional a la dimensión fiscal y el costo real del financiamiento del Tesoro a la de financiamiento.", adr: "0072" },
      { fecha: "2026-08-11", cambio: "El indicador de agregados monetarios se reemplaza por «Liquidez en pesos y presión compradora de divisas», que cruza cuánta liquidez sigue en pesos con cuántos dólares compra el sector privado.", adr: "0192" },
      { fecha: "2026-08-25", cambio: "Los pagos de servicios digitales salen del índice: sus dos insumos necesitaban signos opuestos y el compuesto los sumaba con el mismo. La inversión queda medida sólo por la inversión física.", adr: "0262" },
      { fecha: "2026-08-21", cambio: "Cada dimensión pasa a publicar su serie mensual, con la misma agregación del índice y los mismos meses. No cambia ningún indicador, peso ni banda: expone la capa del medio, que hasta ahora sólo existía como el valor del mes.", adr: "0231" },
      { fecha: "2026-09-16", cambio: "Entra la recaudación del impuesto al valor agregado (IVA) y del impuesto al cheque, en términos reales, como señal temprana de la actividad.", adr: "0329" },
      { fecha: "2026-10-26", cambio: "La recaudación de IVA y cheque sale del índice: repetía la lectura de la actividad (correlación 0,84 con el estimador mensual de actividad económica [EMAE]) y no la anticipaba. Su peso vuelve a los otros tres indicadores de actividad. El índice baja de 54,2 a 53,9.", adr: "0368" },
      { fecha: "2026-10-26", cambio: "La inflación del mes y la esperada pasan a la escala de los cortes de color: verde hasta 1 % mensual, amarillo hasta 2 %, naranja hasta 3 %. El índice baja de 61,5 a 54,2.", adr: "0367" },
      { fecha: "2026-09-30", cambio: "Los cortes de la inversión física se corren 0,17 puntos, lo que crece la población por año: invertir menos que eso es invertir menos por habitante.", adr: "0341" },
      { fecha: "2026-10-16", cambio: "La dimensión de inversión (12%, sólo la inversión física) se fusiona con la de actividad (11%) en «Actividad e inversión», con 23%: el índice pasa de seis a cinco dimensiones (26 / 24 / 16 / 23 / 11 %). Dentro, la inversión física pesa 30% y los cuatro de actividad conservan su proporción. Con los datos de octubre, el índice pasa de 62,5 a 61,6." },
      { fecha: "2026-11-13", cambio: "Las reservas se miden con tres indicadores —brutas, netas en la medición estricta de las consultoras y cumplimiento de la meta del Fondo Monetario Internacional— que se reparten en partes iguales el 5,44 % que pesaban las netas. La dimensión y los demás indicadores conservan su peso. Reparto provisorio, a confirmar con la dirección.", adr: "0428" },
      { fecha: "2026-10-28", cambio: "Las reservas netas pasan del «Sector externo» a «Estabilidad monetaria-inflacionaria» con el mismo peso en el índice: estabilidad sube de 26 % a 31,44 % y el sector externo baja de 21,2 % a 15,8 %. Cada indicador conserva su peso en el índice, así que el índice macroeconómico no se mueve (52,2 con los datos de octubre de 2026); cambian el puntaje de las dos dimensiones y el reparto cuando falta un dato.", adr: "0409" },
      { fecha: "2026-10-27", cambio: "Las dimensiones se reagrupan: «Viabilidad fiscal-comercial» pasa a «Cuentas fiscales» (resultado primario y recaudación, 19,2 %) y el saldo comercial, las reservas netas y el cruce del tipo de cambio real con los términos del intercambio forman el «Sector externo» (21,2 %); «Capacidad y costo del financiamiento» baja a 10,6 %. Cada indicador conserva su peso en el índice, así que el índice macroeconómico no se mueve (53,9 con los datos de septiembre de 2026).", adr: "0387" },
      { fecha: "2026-10-27", cambio: "El tipo de cambio real y los términos del intercambio vuelven a ser dos tarjetas, cada una con su puntaje, y el cruce de los dos en la matriz pasa a hacerse en la dimensión de competitividad externa. El número de la dimensión y el del índice no cambian (49,8 y 53,9 con los datos de septiembre de 2026). Como el tipo de cambio real vuelve a puntuar con sus umbrales de historia larga, la parte del índice que descansa en anclas calibradas contra el propio período baja de 38% a 33%.", adr: "0375" },
      { fecha: "2026-10-20", cambio: "La dimensión competitividad externa (11%) deja de puntuar el tipo de cambio real solo y pasa a cruzarlo con los términos del intercambio del INDEC en una matriz: el tipo de cambio real dice si el peso está caro o barato, y los términos del intercambio, si ese nivel se sostiene. No cambia ningún peso. Como los cortes de los términos del intercambio se calibran contra la ventana desde fines de 2023, la parte del índice que descansa en anclas calibradas contra el propio período sube de 27% a 38%.", adr: "0360" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, el color del índice corta en 75, 50 y 25 (antes 60, 40 y 20), y las palabras de la tabla de lectura se alinean con esos cortes: 25, 50, 75 y 87,5 (antes 20, 40, 60 y 80). Esta ficha seguía mostrando los cortes viejos.", adr: "0427" },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // Macro — resto de los indicadores del ITCM
  // ═══════════════════════════════════════════════════════════════════════
  reservas_bcra: {
    tipo: "indicador",
    id: "reservas_bcra",
    cinturon: "macro",
    rezago: "La planilla de reservas y liquidez del Banco Central de la República Argentina (BCRA) se publica entre 20 y 23 días después del cierre de cada mes (medido sobre las planillas de enero a septiembre de 2026); el informe la incorpora automáticamente.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "Planilla del Estándar Especial de Divulgación de Datos (SDDS) «Reservas internacionales y liquidez en moneda extranjera»",
      serie: "Planilla mensual temp{MM}{AA}.pdf",
      url: "https://www.bcra.gob.ar/reservas-internacionales-y-base-monetaria/",
      acceso: "Automático: se lee la planilla oficial del mes; las reservas brutas que trae se validan contra las de la API de estadísticas.",
    },
    transformaciones: [
      "Medición estricta: activos de reserva (I.A) más los drenajes de corto plazo de la Sección II, que la planilla publica con signo negativo: préstamos y depósitos en moneda extranjera, que incluyen los encajes de los depósitos en dólares (II.1); swaps y futuros, que incluyen el swap con el Banco Popular de China (II.2); y pases con bancos (II.3).",
      "Es la medición que publican las consultoras: reservas brutas menos encajes, swaps y pases. La misma fórmula se aplica a todos los meses de la serie.",
      "Los depósitos del Tesoro en dólares y el tramo de vencimientos de más de tres meses a un año, que sumaba la estimación anterior, se siguen leyendo y quedan registrados en el detalle de los datos, pero no entran al valor.",
    ],
    anclas: {
      bandas: [
        { banda: "> 28.229", puntaje: 100 },
        { banda: "19.032 – 28.229", puntaje: 85 },
        { banda: "9.835 – 19.032", puntaje: 65 },
        { banda: "638 – 9.835", puntaje: 45 },
        { banda: "-8.559 – 638", puntaje: 25 },
        { banda: "≤ -8.559", puntaje: 10 },
      ],
      puntos: [[-8559, 10], [-3960.5, 25], [5236.5, 45], [14433.5, 65], [23630.5, 85], [28229, 100]],
      unidadCorta: "millones de dólares netos",
    },
    dobleUso: "La misma medición, en variación desde la base de cada meta, alimenta el cumplimiento de la meta de reservas del programa con el Fondo Monetario Internacional; las reservas brutas que trae la planilla son las de la tarjeta de reservas brutas.",
    limitaciones: [
      "«Reservas netas» no es un número único: es un espectro según qué pasivos se descuentan. Esta es la definición estricta de mercado. La del Fondo Monetario Internacional para su meta descuenta además, entre otros, los préstamos del propio Fondo y valúa a tipos de cambio del programa, y por eso da más baja.",
      "Incluye el oro y los derechos especiales de giro: no son dólares de libre disponibilidad inmediata.",
      "Las anclas son conceptuales, en torno al cero (el Banco Central sin dólares propios), y no se recalibraron al pasar a la medición estricta: el método de cortes en la historia previa al mandato necesita una serie anterior a diciembre de 2023 y el Banco Central retiró esas planillas. Con la medición estricta el cero dice exactamente eso; con la anterior, que sumaba los depósitos del Tesoro, no.",
      "El dato es a cierre de mes; el número diario que circula en el mercado puede diferir en algunos cientos de millones por la fecha de corte.",
      "El BCRA retira las planillas viejas de su sitio: la serie histórica propia solo llega hasta mediados de 2024 hacia atrás.",
    ],
    faltantes: "Sin planilla completa del mes, se conserva el último resultado con su fecha y marcado como desactualizado; no se reemplaza por otra fórmula. Si falta el balance del Tesoro, el valor sale igual y sólo quedan vacíos los componentes de la estimación anterior. Si no hay resultado utilizable, su peso queda entre las otras dos mediciones de reservas, que computan como un solo indicador; no pasa a la inflación ni al resto de la dimensión.",
    revisiones: "La planilla publicada no se revisa; el informe reconstruye la serie completa releyendo todas las planillas disponibles en cada actualización.",
    cambios: [
      { fecha: "2026-11-14", cambio: "Reparto confirmado por la dirección: el 5,44 % del índice macroeconómico se divide en reservas brutas 30 %, reservas netas 30 % y cumplimiento de la meta del Fondo Monetario Internacional 40 %. Esta tarjeta (reservas netas) pesa el 30 % del bloque. Las tres computan como un solo indicador de reservas: si falta una, su peso queda entre las otras dos.", adr: "0428" },
      { fecha: "2026-11-13", cambio: "A pedido de la dirección, el valor pasa a la medición estricta que publican las consultoras —reservas brutas menos encajes, swaps y pases—, en la tarjeta y en toda la serie. Deja de sumar los depósitos del Tesoro y el tramo de vencimientos de más de tres meses a un año: con septiembre de 2026, de 10.725 a 7.465 millones de dólares. La escala se recalibra con la historia previa al mandato (media y desvíos de las reservas netas de diciembre de 2017 a noviembre de 2023, recuperadas de copias archivadas de las planillas del Banco Central): verde desde 9.835 millones con el semáforo vigente. El peso de las reservas en el índice (5,44 %) se reparte ahora en partes iguales con las reservas brutas y el cumplimiento de la meta del Fondo Monetario Internacional: esta tarjeta pasa a pesar un tercio.", adr: "0428" },
      { fecha: "2026-10-28", cambio: "La tabla de colores separa el rojo (menos de 1.250 millones) del naranja, que se mostraban fusionados por un error del motor. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-10-28", cambio: "Pasa del «Sector externo» a «Estabilidad monetaria-inflacionaria», junto con la inflación, las expectativas y el desequilibrio monetario: las reservas netas son el respaldo en dólares de la moneda. Su peso en el índice macroeconómico no cambia (5,44 %) y el índice tampoco.", adr: "0409" },
      { fecha: "2026-10-27", cambio: "Pasa de «Capacidad y costo del financiamiento» al «Sector externo», junto con el saldo comercial y el cruce del tipo de cambio real con los términos del intercambio. Su peso en el índice macroeconómico no cambia (5,44 %).", adr: "0387" },
      { fecha: "2026-10-27", cambio: "Se contrasta el número con tres estimaciones públicas y la ficha lo declara: coincide con la medición convencional del Banco Central y queda muy por encima de las definiciones más exigentes. No cambia el cálculo." },
      { fecha: "2026-06-26", cambio: "El indicador deja las reservas brutas del documento original y pasa a las netas «a secas», con los tres términos calculados de fuentes oficiales y escala propia." },
      { fecha: "2026-09-08", cambio: "Se explicita la fórmula CIGOB y se retiran las equivalencias no demostradas entre el tramo II.1 de más de tres meses a un año y BOPREAL, y entre el resultado y libre disponibilidad. No cambian el cálculo, las bandas ni los pesos; la conciliación por instrumento sigue pendiente.", adr: "0286" },
      { fecha: "2026-09-08", cambio: "Se retira el respaldo que omitía un sumando. Sin insumos completos se conserva el último resultado como desactualizado; historia y parser distinguen dato faltante de cero observado.", adr: "0287" },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas en lugar de escalones por banda." },
    ],
  },

  reservas_brutas: {
    tipo: "indicador",
    id: "reservas_brutas",
    cinturon: "macro",
    rezago: "Serie diaria del Banco Central de la República Argentina (BCRA), provisoria, que se publica con algunos días hábiles de demora: el 13 de noviembre de 2026 el último dato era del 5 de noviembre.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "Reservas internacionales del Banco Central, en millones de dólares (serie diaria)",
      serie: "API de Estadísticas Monetarias del BCRA, versión 4.0, variable 1",
      url: "https://www.bcra.gob.ar/PublicacionesEstadisticas/Principales_variables.asp",
      acceso: "Automático: API pública del BCRA.",
    },
    transformaciones: [
      "La tarjeta muestra el último dato diario publicado; el gráfico, el último dato de cada mes, igual que las reservas netas, que son a cierre de mes.",
    ],
    anclas: {
      bandas: [
        { banda: "> 68.123", puntaje: 100 },
        { banda: "56.748 – 68.123", puntaje: 85 },
        { banda: "45.373 – 56.748", puntaje: 65 },
        { banda: "33.998 – 45.373", puntaje: 45 },
        { banda: "22.623 – 33.998", puntaje: 25 },
        { banda: "≤ 22.623", puntaje: 10 },
      ],
      puntos: [[22623, 10], [28310.5, 25], [39685.5, 45], [51060.5, 65], [62435.5, 85], [68123, 100]],
      unidadCorta: "millones de dólares",
    },
    dobleUso: "Las reservas brutas son el punto de partida de las reservas netas: la planilla de reservas trae el mismo número a cierre de mes y el informe controla que coincidan.",
    limitaciones: [
      "Mide el tamaño del colchón, no cuánto es propio: incluye los encajes de los depósitos en dólares, el swap con el Banco Popular de China y los pases con bancos, que el Banco Central debe. Por eso se lee junto con las reservas netas.",
      "Los cortes salen de la historia anterior al Gobierno, de diciembre de 2017 a noviembre de 2023 (72 cierres de mes): la media (45.373 millones) y uno y dos desvíos (11.375 millones). No hay un cero con significado, por eso el centro es la media. Son dólares corrientes: la ventana de seis años limita la diferencia de poder de compra, pero no la elimina.",
      "El dato diario es provisorio y el Banco Central puede corregirlo en los días siguientes.",
    ],
    faltantes: "Si la API no responde, se conserva el último valor con su fecha, señalado como desactualizado; sin ningún valor, su peso queda entre las otras dos mediciones de reservas, que computan como un solo indicador; no pasa a la inflación ni al resto de la dimensión.",
    revisiones: "La serie se baja completa en cada actualización, así que absorbe las correcciones del Banco Central.",
    cambios: [
      { fecha: "2026-11-14", cambio: "Reparto confirmado por la dirección: el 5,44 % del índice macroeconómico se divide en reservas brutas 30 %, reservas netas 30 % y cumplimiento de la meta del Fondo Monetario Internacional 40 %. Esta tarjeta (reservas brutas) pesa el 30 % del bloque. Las tres computan como un solo indicador de reservas: si falta una, su peso queda entre las otras dos.", adr: "0428" },
      { fecha: "2026-11-13", cambio: "Alta del indicador, a pedido de la dirección: las reservas se leen con tres tarjetas (brutas, netas y cumplimiento de la meta del Fondo Monetario Internacional) que se reparten en partes iguales el 5,44 % del índice macroeconómico que pesaban las netas. Reparto provisorio, a confirmar.", adr: "0428" },
    ],
  },

  meta_reservas_fmi: {
    tipo: "indicador",
    id: "meta_reservas_fmi",
    cinturon: "macro",
    rezago: "El mismo de las reservas netas: la planilla del Banco Central sale entre 20 y 23 días después del cierre de cada mes. El resultado oficial del Fondo Monetario Internacional para cada fecha de prueba sale recién con la revisión siguiente del programa.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA) para el dato; Fondo Monetario Internacional (FMI) para la meta",
      operacion: "Reservas netas estrictas de la planilla del Estándar Especial de Divulgación de Datos (SDDS) «Reservas internacionales y liquidez en moneda extranjera», contra las metas de reservas internacionales netas del programa de Servicio Ampliado (informe del staff de la segunda revisión, mayo de 2026)",
      serie: "Planilla mensual temp{MM}{AA}.pdf + tabla de metas data/macro/metas_reservas_fmi.json",
      url: "https://www.imf.org/en/Countries/ARG",
      acceso: "Automático para el dato; las metas y los resultados oficiales se cargan a mano en la tabla, con su fuente.",
    },
    transformaciones: [
      "Metas cargadas: subir al menos 8.000 millones de dólares entre el 31 de diciembre de 2025 y el 31 de diciembre de 2026 (criterio de desempeño; en los términos del memorando técnico, de −12,1 a −4,1 miles de millones acumulados desde fines de 2024), y 4.500 millones más entre el 31 de diciembre de 2026 y el 30 de junio de 2027 (meta indicativa; hasta +0,4 miles de millones acumulados desde fines de 2024).",
      "Como el Fondo no publica la reserva neta mensual, la acumulación se estima con la variación de las reservas netas estrictas de la planilla del Banco Central desde la base de la meta vigente.",
      "Esa acumulación se divide por la meta repartida en partes iguales por mes (la meta por los meses transcurridos, sobre los meses de la meta) y se expresa en %: 100 % es ir al ritmo justo. Sin el reparto, un enero que acumula al ritmo exacto del año daría 8 % y saldría rojo.",
      "Cuando el Fondo publica el resultado oficial de una fecha de prueba, se carga en la tabla y reemplaza a la estimación en ese mes.",
    ],
    anclas: {
      bandas: [
        { banda: "> 150", puntaje: 100 },
        { banda: "100 – 150", puntaje: 75 },
        { banda: "75 – 100", puntaje: 50 },
        { banda: "50 – 75", puntaje: 25 },
        { banda: "≤ 50", puntaje: 10 },
      ],
      puntos: [[0, 10], [50, 25], [75, 50], [100, 75], [150, 100]],
      unidadCorta: "% de la meta prorrateada",
    },
    dobleUso: "Usa la misma medición que la tarjeta de reservas netas, en variación desde la base de la meta en lugar de nivel.",
    limitaciones: [
      "Es una estimación propia, no el dato oficial. La reserva neta del memorando técnico del programa tiene otra definición: valúa a tipos de cambio del programa, descuenta el crédito neto del propio Fondo y otros pasivos, y su variación puede diferir de la de la planilla en cientos o miles de millones. El resultado oficial sale en cada revisión: para junio de 2026, el Fondo informó un sobrecumplimiento de unos 4.000 millones de dólares en el acuerdo técnico del 27 de octubre de 2026.",
      "La meta es de acumulación de reservas netas, no de compras de divisas: el Banco Central puede comprar mucho y acumular menos si usa esos dólares para pagar deuda.",
      "El reparto mensual es lineal y la acumulación real no lo es: la cosecha concentra ingresos en el segundo trimestre y los vencimientos de deuda se agrupan en enero y julio. Un mes por debajo del 100 % no anticipa por sí solo un incumplimiento en la fecha de prueba.",
      "Los cortes de color están decididos en la unidad del indicador: cumplir la meta es verde, 75 % amarillo, 50 % naranja y menos rojo. No acumular nada (0 %) es el piso; sobrecumplir por la mitad (150 %), el techo.",
      "Las metas pueden cambiar en cada revisión del programa (se ajustan por desembolsos, por ejemplo). La tabla registra la revisión de la que sale cada una.",
    ],
    faltantes: "Si falta la planilla del mes o la de la base, se conserva el último resultado con su fecha, marcado como desactualizado. Si el mes no tiene meta cargada en la tabla, no se publica valor: su peso queda entre las otras dos mediciones de reservas, que computan como un solo indicador; no pasa a la inflación ni al resto de la dimensión. La serie empieza en enero de 2026, el primer mes con meta cargada.",
    revisiones: "Las planillas no se revisan; la serie se recalcula completa en cada actualización y cambia si se carga un resultado oficial o una meta revisada.",
    cambios: [
      { fecha: "2026-11-14", cambio: "Reparto confirmado por la dirección: el 5,44 % del índice macroeconómico se divide en reservas brutas 30 %, reservas netas 30 % y cumplimiento de la meta del Fondo Monetario Internacional 40 %. Esta tarjeta (cumplimiento de la meta del Fondo Monetario Internacional) pesa el 40 % del bloque. Las tres computan como un solo indicador de reservas: si falta una, su peso queda entre las otras dos.", adr: "0428" },
      { fecha: "2026-11-13", cambio: "Alta del indicador, a pedido de la dirección: avance de la acumulación de reservas netas contra la meta del programa con el Fondo Monetario Internacional, prorrateada al mes. Se reparte en partes iguales con las reservas brutas y las netas el 5,44 % del índice macroeconómico que pesaban las netas. Reparto provisorio, a confirmar.", adr: "0428" },
    ],
  },

  idc: {
    tipo: "indicador",
    id: "idc",
    cinturon: "macro",
    rezago: "La capacidad prestable se publica para el último mes con índice de precios al consumidor (IPC) cerrado: unas dos semanas después de mediados del mes siguiente.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA: tasa de plazos fijos mayoristas [BADLAR], depósitos y préstamos privados) + Instituto Nacional de Estadística y Censos (INDEC: índice de precios al consumidor como deflactor)",
      operacion: "Estadísticas monetarias del BCRA: BADLAR bancos privados, depósitos del sector privado y préstamos al sector privado; índice compuesto de elaboración propia",
      serie: "API de Estadísticas Monetarias del BCRA (variables 7, 100 y 117) + IPC 148.3_INIVELNAL_DICI_M_26 (datos.gob.ar)",
      url: "https://www.bcra.gob.ar/PublicacionesEstadisticas/Principales_variables.asp",
      acceso: "Automático: API pública del BCRA y API de series de datos.gob.ar; el índice se calcula en el propio informe.",
    },
    transformaciones: [
      "Tres niveles mensuales: la tasa real que reciben los depositantes (precio), el crecimiento interanual real de los depósitos privados (volumen) y la holgura entre depósitos y préstamos (asignación).",
      "Cada nivel se compara contra toda su propia historia (2018 en adelante) y se expresa en desvíos estándar: 0 es el mes histórico típico.",
      "Combinación 30% precio + 40% volumen + 30% asignación; por encima de 0 la capacidad es mayor a la habitual y por debajo, menor. Con las anclas de abajo, en el semáforo de la tarjeta, desde 0,45 es verde, de −0,3 a 0,45 amarillo, de −0,85 a −0,3 naranja y por debajo de −0,85 rojo. El mes típico (0) queda en amarillo.",
    ],
    anclas: {
      bandas: [
        { banda: "> +1 σ", puntaje: 100 },
        { banda: "+0,5 – +1 σ", puntaje: 85 },
        { banda: "−0,5 – +0,5 σ", puntaje: 60 },
        { banda: "−1 – −0,5 σ", puntaje: 35 },
        { banda: "≤ −1 σ", puntaje: 10 },
      ],
      puntos: [[-1, 10], [-0.75, 35], [0, 60], [0.75, 85], [1, 100]],
      unidadCorta: "σ",
    },
    dobleUso: "Comparte insumos con otros indicadores del sistema: los depósitos privados también entraban a la brecha de crecimiento real entre agregados monetarios (fuera del índice desde agosto de 2026), y la tasa BADLAR se sigue extrayendo como insumo aunque no se publique como indicador propio.",
    limitaciones: [
      "Queda una correlación residual entre los componentes de volumen y asignación (ambos usan los depósitos), remanente declarado del rediseño.",
      "Sin pretensión predictiva, y con la validación en contra documentada: sobre más de cien meses, la capacidad prestable no anticipa el crédito futuro. Es un descriptor del estado de las condiciones de fondeo, no un pronóstico.",
      "Los desvíos se recalculan contra la historia completa en cada actualización: los puntos históricos pueden moverse levemente entre ediciones.",
    ],
    faltantes: "Si la historia disponible baja de 60 meses o falla algún insumo, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión de financiamiento se renormalizan.",
    revisiones: "Al redefinirse la métrica, el histórico de la versión anterior se purgó: la serie publicada es homogénea. Se regenera completa en cada actualización.",
    cambios: [
      { fecha: "2026-11-01", cambio: "La tasa BADLAR que publica el Banco Central es nominal anual y se pasaba a mensual como si fuera efectiva (raíz doceava). Ahora se divide por 12, que es la tasa mensual de un depósito a 30 días. El componente de precio de septiembre de 2026 pasa de −0,21 a −0,03 puntos reales; se recalcula toda la serie y su estandarización.", adr: "0416" },
      { fecha: "2026-10-27", cambio: "Las reservas netas salen de «Capacidad y costo del financiamiento» y pasan al «Sector externo». El peso de este indicador en el índice macroeconómico no cambia (3,36 %).", adr: "0387" },
      { fecha: "2026-06-26", cambio: "Nace la capacidad prestable en reemplazo de la tasa BADLAR dentro de la dimensión de financiamiento, como índice de ratios mensuales." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-04", cambio: "Rediseño de la métrica: pasa de ratios mes a mes a niveles estandarizados contra la propia historia, publicados en desvíos estándar." },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Capacidad prestable (IdC)» a «Capacidad prestable». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna, que ya estaba traducida en el texto.", adr: "0311" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, los cortes de color en la unidad del indicador pasan a 0,45, −0,3 y −0,85 (antes 0, −0,6 y −0,9): el mes típico deja de ser verde y pasa a amarillo. No cambian las anclas del puntaje.", adr: "0427" },
    ],
  },

  emae_ia: {
    tipo: "indicador",
    id: "emae_ia",
    cinturon: "macro",
    rezago: "El Instituto Nacional de Estadística y Censos (INDEC) publica el estimador mensual de actividad económica (EMAE) de cada mes hacia fines del segundo mes siguiente (unos 2 meses de demora). Entre los indicadores mensuales es de los más rezagados; los términos del intercambio, que son trimestrales, lo superan.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "EMAE — Estimador Mensual de Actividad Económica, variación interanual de la serie original (base 2004)",
      serie: "Catálogo API-INDEC · estimador mensual de actividad económica, nivel general (variación interanual de la serie original)",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-9-48",
      acceso: "Automático: API del propio INDEC (Catálogo API-INDEC), con token. Si no responde, la copia de la API de series de tiempo de datos.gob.ar, que llega un mes más tarde.",
    },
    transformaciones: [
      "La variación interanual viene calculada por la fuente; la única transformación es de formato (fracción a porcentaje).",
    ],
    anclas: {
      bandas: [
        { banda: "> 5", puntaje: 100 },
        { banda: "3 – 5", puntaje: 80 },
        { banda: "0 – 3", puntaje: 60 },
        { banda: "−2 – 0", puntaje: 40 },
        { banda: "−5 – −2", puntaje: 20 },
        { banda: "≤ −5", puntaje: 5 },
      ],
      puntos: [[-5, 5], [-3.5, 20], [-1, 40], [1.5, 60], [4, 80], [5, 100]],
      unidadCorta: "% interanual",
    },
    dobleUso: "La misma serie se extrae también como insumo de contexto en el cinturón de impacto social.",
    limitaciones: [
      "El EMAE es provisorio y el INDEC lo revisa hacia atrás con cada publicación; la serie del informe absorbe esas revisiones al regenerarse.",
      "Comparte dimensión con el índice de producción industrial (IPI) manufacturero, que aporta la segunda lectura de actividad; hasta julio de 2026 era la única variable, y toda la lectura de actividad del índice colgaba de un solo dato.",
    ],
    faltantes: "Si el dato falta, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el peso se redistribuye entre los otros indicadores de la dimensión.",
    revisiones: "La fuente revisa (serie provisoria); el informe regenera la serie completa en cada actualización y puntúa siempre el último dato publicado, sin proyecciones propias.",
    cambios: [
      { fecha: "2026-11-02", cambio: "El dato pasa a leerse de la API del propio INDEC en lugar de la copia de datos.gob.ar, que llegaba un mes tarde y sin las revisiones más recientes: el 2 de noviembre de 2026 la copia terminaba en julio y el INDEC ya había publicado agosto. Es la misma serie; los meses de 2026 cambian hasta 0,06 puntos por la revisión que el INDEC publicó con agosto.", adr: "0417" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Actividad económica (frente a un año atrás)» y la unidad a «% frente a un año atrás», sin siglas. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-06", cambio: "En el índice desde la paramétrica original como única variable de actividad; su peso de dimensión bajó de 15% a 13% y luego a 11% al incorporarse las dimensiones de competitividad e inversión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-18", cambio: "Deja de ser la única variable de la dimensión: pasa a pesar 65% junto al IPI manufacturero (35%)." },
      { fecha: "2026-07-25", cambio: "Su peso dentro de la dimensión baja de 80% a 60% al incorporarse la amplitud del crecimiento, que lee la misma fuente en su apertura por sectores." },
      { fecha: "2026-10-16", cambio: "Desde el 16 de octubre de 2026 la dimensión pasa a llamarse «Actividad e inversión» (23% del índice macroeconómico) y suma la inversión física con 30%. Su peso dentro de la dimensión baja de 52,8% a 37,0%, conservando la proporción con los otros tres indicadores de actividad; en el índice sube de 5,8% a 8,5%. Esas cifras son las del 16 de octubre de 2026: desde que salió la recaudación del impuesto al valor agregado y del impuesto al cheque el peso vigente es el que publica la tarjeta." },
    ],
  },

  empleo_registrado: {
    tipo: "indicador",
    id: "empleo_registrado",
    cinturon: "vida_cotidiana",
    rezago: "Los datos del Sistema Integrado Previsional se publican con alrededor de tres meses de rezago: son declaraciones de las empresas que se consolidan y se revisan.",
    fuente: {
      organismo: "Ministerio de Capital Humano — Sistema Integrado Previsional Argentino (SIPA)",
      operacion: "Trabajadores registrados según modalidad ocupacional principal — asalariados del sector privado, en miles de personas",
      serie: "151.1_AARIADODAD_2012_M_31 · API de Series de Tiempo (datos.gob.ar)",
      url: "https://www.argentina.gob.ar/trabajo/estadisticas",
      acceso: "Automático: API pública de series de tiempo.",
    },
    transformaciones: [
      "La tarjeta publica el nivel en miles de puestos; el índice del cinturón lo expresa en base 100 contra el promedio del último trimestre de 2023, la misma línea de base que el resto de los componentes.",
      "Se usa la serie con estacionalidad, no la desestacionalizada, porque la comparación es contra una base fija de tres meses y no contra el mes anterior: la estacionalidad de la base y la del mes corriente se compensan.",
      "No se invierte: más empleo registrado es mejor, de modo que el índice sube cuando la situación mejora.",
    ],
    limitaciones: [
      "Cuenta puestos registrados, no personas ocupadas. Un trabajador con dos empleos registrados cuenta dos veces, y todo el empleo no registrado —alrededor de un tercio del total en la Argentina— queda afuera por definición.",
      "Sólo mira al sector privado. El empleo público se publica por separado y no entra: la dimensión describe las condiciones del mercado de trabajo que enfrenta un hogar, y el tamaño del Estado ya se mide en el cinturón de gestión. Sumarlo acá haría que una reducción de la planta estatal empeorara este cinturón al mismo tiempo que mejora el otro, con el mismo dato.",
      "Las declaraciones se revisan hacia atrás durante varios meses, de modo que los últimos puntos de la serie pueden moverse.",
      "Un puesto registrado no dice nada sobre el salario que paga: el indicador no captura si el empleo que queda está mejor o peor remunerado que el que se perdió.",
    ],
    faltantes: "Si falta el dato, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el peso se redistribuye entre los otros tres componentes de la dimensión.",
    revisiones: "La fuente revisa sus series al consolidar declaraciones; el informe regenera la serie completa en cada actualización.",
    cambios: [
      { fecha: "2026-07-25", cambio: "Entra al índice como componente principal de la dimensión de empleo, con el treinta y cinco por ciento. Hasta entonces la dimensión se llamaba así pero ninguno de sus cuatro componentes medía empleo: eran indicadores de producción, de construcción, de subocupacion_demandante y un índice líder." },
      { fecha: "2026-10-27", cambio: "Sale de la dimensión de empleo por decisión de la reunión del 26 de octubre de 2026: la dimensión pasa a medirse con la ocupación de la Encuesta Permanente de Hogares (EPH), que cuenta a toda la población ocupada y no sólo al trabajo formal asalariado privado. Se sigue relevando y su serie se publica como archivo.", adr: "0383" },
    ],
  },

  cobertura_judicial: {
    tipo: "indicador",
    id: "cobertura_judicial",
    cinturon: "politica",
    rezago: "Actualización irregular. La serie sólo avanza hasta la fecha revisada de los registros complementarios; ejecutar el colector no extiende esa fecha. Un nuevo padrón requiere volver a conciliar los ajustes.",
    fuente: {
      organismo: "Ministerio de Justicia, Boletín Oficial y Consejo de la Magistratura",
      operacion: "Padrón de magistrados, designaciones y renuncias, conciliados con normas y bajas documentadas",
      serie: "Tres planillas oficiales y registros complementarios versionados con fuente por movimiento",
      url: "https://datos.jus.gob.ar/dataset/magistrados-justicia-federal-y-de-la-justicia-nacional",
      acceso: "Mixto: descarga automática de planillas y revisión documentada de movimientos netos, actos posteriores y bajas. Los ajustes se conservan en data/politica/cobertura_judicial_movimientos.json y cobertura_judicial_bajas.json. No se amplía el corte sin revisar esos registros.",
    },
    transformaciones: [
      "Se consideran únicamente los cargos de juez en órganos habilitados: los tribunales creados por ley pero todavía no puestos en funcionamiento no forman parte del denominador, porque no hay nada que cubrir.",
      "Un cargo marcado como vacante cuenta como no cubierto aunque tenga subrogante a cargo. La subrogancia se publica aparte, en el detalle de la tarjeta.",
      "Hay una excepción, y la fuente la distingue bien: un puñado de cargos tiene juez designado que está de licencia, con un subrogante a cargo mientras tanto. Ese cargo no figura como vacante, porque el juez existe y el cargo es suyo, aunque quien firme sea el subrogante. Al cinco de junio de 2026 son seis casos.",
      "La serie mensual se reconstruye desde el padrón con movimientos netos de jueces de tribunales inferiores. Se excluyen fiscales, defensores, Corte Suprema, renovaciones y conjueces. Una promoción de un titular ya contado no suma una persona nueva. Las normas complementarias reemplazan el efecto del mismo registro si después aparece en la planilla; no se duplican.",
      "Las bajas comprobadas que seguían figurando como no vacantes corrigen el ancla sin modificar la fuente original. Hacia atrás se resta el flujo neto entre el mes y el padrón; hacia adelante se suma. El 5 de junio de 2026 la foto original tiene 610 cargos no vacantes: una baja omitida lleva el ancla estimada a 609. La composición original se conserva por separado.",
    ],
    anclas: {
      bandas: [
        { banda: "> 90", puntaje: 100 },
        { banda: "80 – 90", puntaje: 85 },
        { banda: "70 – 80", puntaje: 65 },
        { banda: "60 – 70", puntaje: 40 },
        { banda: "≤ 60", puntaje: 10 },
      ],
      puntos: [[60, 10], [65, 40], [75, 65], [85, 85], [90, 100]],
      unidadCorta: "% cubierto",
    },
    limitaciones: [
      "Mide la capacidad de integrar el Poder Judicial, no su comportamiento. No dice nada sobre cómo falla la Justicia, con qué velocidad resuelve ni en qué sentido lo hace.",
      "El total de cargos se mantiene constante a lo largo de la serie reconstruida. La creación o habilitación de tribunales nuevos en el período movería el denominador y no está incorporada, de modo que la reconstrucción es más confiable cerca de la fecha del padrón que en su extremo inicial.",
      "Las subrogancias se descuentan por completo, lo que es una decisión metodológica discutible: un juzgado con subrogante funciona, aunque de forma precaria. La composición se publica para que el lector pueda hacer la lectura contraria.",
      "Es una estimación de títulos designados, no un censo de jueces en ejercicio: no certifica fechas de jura ni exhaustividad de fallecimientos. Los traslados se compensan en el agregado bajo continuidad del titular; las fechas de salida y toma de posesión pueden diferir.",
      "Los destinos no habilitados en el padrón no se agregan sin acreditar habilitación. El traslado de Fraga a San Justo (918/2026) requiere verificar cuándo deja el cargo de origen: el ajuste provisional neto cero puede sobreestimar un cargo del universo fijo. Este límite no se presenta como validación cerrada del stock.",
    ],
    faltantes: "Si los archivos no se pueden leer o el padrón requiere una nueva conciliación, se mantiene el último valor disponible, señalado como desactualizado. Sin valor previo, su peso se redistribuye entre los demás componentes de poder legislativo.",
    revisiones: "Un padrón nuevo obliga a revisar los ajustes antes de reanclar. La corrección de flujos y bajas puede revisar toda la historia; un salto entre versiones no es necesariamente un cambio ocurrido ese mes. La actividad de concursos sirve como contraste institucional de la reactivación, pero no demuestra por sí sola cuántos cargos se cubrieron.",
    cambios: [
      { fecha: "2026-11-04", cambio: "Pasa a la dimensión de poder legislativo, porque cada pliego necesita el acuerdo del Senado, y la dimensión del Poder Judicial se disuelve. Pesa el 20% de poder legislativo, que queda con el 38,71% del índice: el 7,7% del índice político, contra el 16,13% que pesaba como único componente del Poder Judicial. Con los datos del 4 de noviembre de 2026 poder legislativo pasa de 61,2 a 61,0 y el índice político de 67,7 a 67,6.", adr: "0422" },
      { fecha: "2026-10-27", cambio: "Pasa a ser el único componente de la dimensión del Poder Judicial: salen la tasa de resolución de la Corte y la actividad de las comisiones de control del Consejo, que miden a la Justicia y no al Poder Ejecutivo. La cobertura se mantiene porque el Ejecutivo eleva los pliegos. Con los datos del 27 de octubre de 2026 la dimensión pasa de 57,1 a 62,0 y el índice político de 71,6 a 72,4.", adr: "0374" },
      { fecha: "2026-09-08", cambio: "Reconstrucción con altas netas, normas posteriores a la planilla y bajas documentadas; ancla original separada de la corregida, corte limitado a la revisión y límites explícitos sobre juras, habilitaciones y fallecimientos.", adr: "0298" },
      { fecha: "2026-09-08", cambio: "Se excluyen movimientos de la Corte Suprema y renovaciones verificadas, que no son altas netas de tribunales inferiores. La conciliación integral de promociones, nuevas normas y universo habilitado continúa abierta; todavía no se certifica el stock reconstruido.", adr: "0297" },
      { fecha: "2026-07-25", cambio: "Entra al índice como único indicador de la dimensión nueva del Poder Judicial, con el quince por ciento del cinturón. La serie se reconstruyó completa desde diciembre de 2023." },
      { fecha: "2026-08-25", cambio: "La tarjeta publica numerador, denominador y la fecha de cada uno. El valor no cambió —69,63%— pero antes se explicaba con «604 de 955 cargos», que es 63,25%: el porcentaje contaba cargos no vacantes al corte de la corrida y el texto contaba cargos con titular a la fecha del padrón. Ahora se publican los dos cortes por separado y el inventario de designaciones y renuncias que los une. Se descartan además los registros con fecha posterior a hoy.", adr: "0240" },
    ],
  },

  produccion_legislativa: {
    tipo: "indicador",
    id: "produccion_legislativa",
    cinturon: "politica",
    rezago: "La carga del catálogo tiene un rezago no garantizado. Se informa la última sanción registrada y se excluye el mes en curso; un mes calendario cerrado no asegura que todas sus leyes ya estén cargadas.",
    fuente: {
      organismo: "Cámaras de Diputados y Senadores",
      operacion: "Catálogo de leyes sancionadas más sanciones omitidas cotejadas en el Boletín Oficial, diarios de sesiones y boletines parlamentarios",
      serie: "Recurso del portal de datos abiertos, consultado por su interfaz de datos",
      url: "https://datos.hcdn.gob.ar/dataset/leyes-sancionadas",
      acceso: "Catálogo automático por API; complementos curados con enlace al original y fecha de revisión manual. No se garantiza actualización automática del registro complementario.",
    },
    transformaciones: [
      "Cuenta leyes sancionadas, no publicadas en el Boletín Oficial. Por eso no es el mismo denominador que «Decretos de necesidad y urgencia por ley», que cuenta leyes publicadas: son dos momentos distintos del trámite y los dos totales de leyes no coinciden.",
      "Se cuentan leyes distintas, identificadas por número o expediente de sanción definitiva verificada, dentro de doce meses calendarios completos hasta el último día del mes informado. Se incluye el primer día del mes inicial y se excluye el primer día del mes siguiente al informado. No se publica el mes en curso.",
      "Se agregan las sanciones omitidas por el catálogo cotejadas en el Boletín Oficial y en diarios de sesiones (registro local revisado el 8 de septiembre de 2026). Se cuenta por ley o, mientras no haya número verificado, por expediente con sanción definitiva documentada. La vinculación por expediente/proyecto evita duplicarlo cuando el catálogo lo incorpora. Las fechas inválidas, futuras o contradictorias impiden actualizar.",
      "No cuentan las leyes que el Poder Ejecutivo vetó en su totalidad, aunque el Congreso después haya insistido con dos tercios: la pregunta es si el Congreso sanciona leyes que el Gobierno acepta, y una ley vetada entera es un desacuerdo, no producción compartida. Las vetadas en parte sí cuentan, porque se promulgaron. Los vetos salen del mismo registro que usan los vetos insistidos del índice; sin ese registro, el indicador no se actualiza.",
      "Más leyes significa menos tensión entre el Congreso y el Gobierno. El desacuerdo abierto lo miden otros dos componentes de la misma dimensión: los vetos insistidos y los decretos derogados.",
    ],
    anclas: {
      bandas: [
        { banda: "> 74", puntaje: 100 },
        { banda: "50 – 74", puntaje: 85 },
        { banda: "35 – 50", puntaje: 65 },
        { banda: "20 – 35", puntaje: 40 },
        { banda: "≤ 20", puntaje: 10 },
      ],
      puntos: [[20, 10], [27.5, 40], [42.5, 65], [62, 85], [74, 100]],
      unidadCorta: "leyes sancionadas (12 meses)",
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde noviembre de 2026 el indicador no integra el índice político: cuenta la actividad del Congreso, no si el Gobierno consigue lo que necesita. La tabla de arriba es la escala con la que puntuaba hasta entonces, y se conserva para leer la serie histórica, que se sigue calculando.",
      "Hasta octubre de 2026 integró la dimensión de poder legislativo; su peso de entonces figura en el registro de cambios.",
    ],
    limitaciones: [
      "Cuenta leyes, no su importancia. Una ley de presupuesto y una que declara una fecha conmemorativa pesan igual.",
      "El umbral de diseño se conserva en 74. El cotejo del 8 de septiembre de 2026 contó 1.320 leyes distintas de 2008-2025, un promedio de 73,3 por año; 74 no es ese promedio exacto ni un óptimo normativo. La referencia abarca mayorías distintas y depende de la exhaustividad del catálogo.",
      "La ventana móvil de doce meses suaviza pero también demora: un cambio de ritmo tarda meses en verse completo.",
      "Una ley sancionada hace poco cuenta mientras no se la vete; si el veto llega después, sale del conteo y la serie se revisa hacia atrás.",
      "La referencia de 74 leyes por año no descuenta los vetos totales de los gobiernos anteriores: compara un conteo sin vetadas contra un promedio que sí las incluye.",
    ],
    faltantes: "Si el portal no responde, se mantiene el último valor disponible, señalado como desactualizado.",
    revisiones: "La carga tardía, la eliminación de duplicados y las correcciones de fechas pueden revisar la historia en ambas direcciones. Una descarga exitosa no certifica exhaustividad.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Mientras el catálogo de leyes sancionadas de la Cámara de Diputados no responda, las leyes y su fecha de sanción se toman de la base abierta de InfoLeg que publica el Ministerio de Justicia. La serie da lo mismo mes por mes (verificado de diciembre de 2023 a octubre de 2026). Esa base sólo trae las leyes ya publicadas en el Boletín Oficial y se actualiza una vez por mes, así que una ley recién sancionada puede tardar en aparecer. No cambia el cálculo.", adr: "0435" },
      { fecha: "2026-11-04", cambio: "Sale del índice político en la revisión de Luis del 3 de noviembre: cuenta la actividad del Congreso, no si el Gobierno consigue lo que necesita, y su universo de leyes sancionadas no se cruza con el de leyes publicadas de «Decretos de necesidad y urgencia por ley». Queda pendiente una medida alternativa. Se sigue calculando. Su 17% de poder legislativo se reparte en el pesaje nuevo de la dimensión.", adr: "0422" },
      { fecha: "2026-10-28", cambio: "En la tarjeta de rezago del índice político pasa de 6 a 6,5 meses: a la mitad de la ventana se le suma la demora de la carga del catálogo. No cambia el valor ni el puntaje.", adr: "0399" },
      { fecha: "2026-10-28", cambio: "Deja de contar las leyes que el Poder Ejecutivo vetó en su totalidad, aunque el Congreso haya insistido, y la pregunta pasa a ser si el Congreso sanciona leyes que el Gobierno acepta: más leyes, menos tensión. Las bandas no cambian. En septiembre de 2026 no había leyes vetadas en la ventana y el dato sigue en 31; en la ventana a agosto de 2025 llegó a haber ocho, y la de entonces pasa de 40 a 32 leyes.", adr: "0398" },
      { fecha: "2026-10-28", cambio: "El rótulo aclara que cuenta leyes sancionadas y la ficha explica la diferencia con «Decretos de necesidad y urgencia por ley», que cuenta leyes publicadas. No cambia el cálculo." },
      { fecha: "2026-09-08", cambio: "Siete sanciones definitivas de agosto omitidas en el catálogo, 27.819 a 27.825; identidad por expediente/proyecto hasta verificar número de ley y deduplicación al incorporarse al catálogo de datos abiertos (CKAN).", adr: "0308" },
      { fecha: "2026-09-08", cambio: "Doce meses completos, deduplicación por ley, corrección del promedio histórico y puntos de interpolación de la ficha alineados con el motor; se conservan las bandas de diseño.", adr: "0306" },
      { fecha: "2026-07-31", cambio: "Entra al índice. Se decidió medir el total de leyes sancionadas y no la proporción de origen del Ejecutivo, porque esa proporción se mueve por el denominador: el numerador es estable entre cinco y diez leyes en todo el período." },
    ],
  },

  judicializacion: {
    tipo: "indicador",
    id: "judicializacion",
    cinturon: "politica",
    rezago: "La base indexa los fallos con demora variable y el punto es anual, de modo que el dato describe un año que ya cerró.",
    fuente: {
      organismo: "Sistema Argentino de Información Jurídica (SAIJ)",
      operacion: "Buscador de jurisprudencia, restringido por jurisdicción",
      serie: "Conteo de sumarios por año, con y sin el término de búsqueda",
      url: "https://www.saij.gob.ar/buscador/jurisprudencia-federal",
      acceso: "Automático: la consulta y el modo de leer los totales quedaron verificados y documentados.",
    },
    transformaciones: [
      "El numerador y el denominador se restringen ambos a jurisdicción federal y nacional. Sin ese filtro, los fallos provinciales contaminan el conteo.",
      "Se publica la proporción y no el conteo. El conteo crudo depende de cuánto publica la base cada año, que varía por razones editoriales y no jurídicas.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 0,8", puntaje: 100 },
        { banda: "0,8 – 1,2", puntaje: 85 },
        { banda: "1,2 – 1,6", puntaje: 65 },
        { banda: "1,6 – 2,0", puntaje: 40 },
        { banda: "> 2,0", puntaje: 10 },
      ],
      puntos: [[0.8, 100], [1.0, 85], [1.4, 65], [1.8, 40], [2.0, 10]],
      unidadCorta: "% de sumarios",
      sinEjemplo: true,
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde agosto de 2026 el indicador está suspendido: su valor no se convierte en puntaje, no pesa en el índice político y no entra en ninguna dimensión. La tabla de arriba es la escala con la que puntuaba hasta entonces, y se conserva para que la serie histórica se pueda leer con la misma regla con que se construyó.",
      "Su 20% de diseño de la dimensión de Poder Judicial no se borró —queda escrito para que un eventual reingreso no tenga que reinventarlo—, pero mientras dure la suspensión lo absorben los componentes activos de la dimensión. Desde octubre de 2026 el único es la cobertura de cargos de juez.",
    ],
    limitaciones: [
      "La proporción corrige el volumen de publicación de la base, pero no un eventual cambio en su mezcla: si la base empezara a publicar sistemáticamente más fallos de un fuero que de otro, el indicador lo leería como un cambio en la judicialización.",
      "Mide cautelares en general, no cautelares contra el Estado nacional. Distinguir el demandado exige leer cada fallo, y el buscador no permite filtrar por eso.",
      "Es anual. No sirve para leer el pulso de un mes.",
    ],
    faltantes: "Si la base no responde, se mantiene el último valor disponible, señalado como desactualizado.",
    revisiones: "El punto del año en curso se recalcula en cada corrida, porque la base sigue indexando fallos de ese año. Al ser un cociente, el numerador y el denominador se recortan juntos y el punto sigue siendo comparable.",
    cambios: [
      { fecha: "2026-07-31", cambio: "Entra al índice como uno de los tres indicadores de comportamiento del Poder Judicial." },
      { fecha: "2026-08-25", cambio: "Sale del índice político. El 1,57% son 114 sumarios que mencionan «medida cautelar» sobre 7.273 publicados por SAIJ, y ese corpus no identifica causas contra el Poder Ejecutivo: una cautelar entre privados cuenta igual. Renombrarlo no alcanzaba, porque para puntuar hay que decidir un signo y más menciones cautelares en la jurisprudencia general no dicen nada sobre el gobierno. Libera su 20% de la dimensión de Poder Judicial, que se reparte entre los otros tres. Se sigue relevando. Vuelve con un universo de causas contra actos del Ejecutivo, con unidad de expediente y no de sumario.", adr: "0255" },
      { fecha: "2026-08-25", cambio: "Se completa la despublicación. El artefacto crudo del informe lo seguía declarando componente vigente del índice político, con un peso del 3% y un puntaje de 54,4 que no eran de hoy sino los de la última corrida en que efectivamente puntuó, congelados por el arrastre del caché. Un consumidor que leyera ese archivo reconstruía un índice político de dieciocho componentes que nadie calculó. Desde ahora todo indicador suspendido se publica como archivo y no como componente: conserva su último valor, su fuente, su fecha y la dimensión donde pesaba, y pierde el estado activo, el peso y el puntaje, que pasan a ser un bloque con el motivo de la suspensión y su condición de reingreso.", adr: "0259" },
    ],
  },

  velocidad_resolucion: {
    tipo: "indicador",
    id: "velocidad_resolucion",
    cinturon: "politica",
    rezago: "El anuario se publica con el año cerrado, de modo que el dato describe el año anterior.",
    fuente: {
      organismo: "Corte Suprema de Justicia de la Nación",
      operacion: "Anuario estadístico, sobre su sistema de gestión judicial",
      serie: "Expedientes ingresados y resueltos por año",
      url: "https://www.csjn.gov.ar/transparencia/datos-estadisticos",
      acceso: "Carga manual anual: los tableros interactivos no admiten consulta automática; el valor se releva de la versión estática de cada hoja y se valida contra el anuario en documento.",
    },
    transformaciones: [
      "Se divide lo resuelto sobre lo ingresado en cada año. Cien por ciento es el punto donde la Corte resuelve exactamente lo que le entra.",
      "Los doce años de la serie se validaron aritméticamente: el saldo que la fuente informa por separado coincide de forma exacta con ingresos menos resueltos en todos los años, sin una sola discrepancia.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 40", puntaje: 100 },
        { banda: "40 – 70", puntaje: 85 },
        { banda: "70 – 100", puntaje: 65 },
        { banda: "100 – 130", puntaje: 40 },
        { banda: "> 130", puntaje: 10 },
      ],
      puntos: [[40, 100], [55, 85], [85, 65], [115, 40], [130, 10]],
      unidadCorta: "% resuelto",
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice político: mide la eficiencia de la Justicia, no algo que dependa del Poder Ejecutivo. La tabla de arriba es la escala con la que puntuaba hasta entonces, y se conserva para leer la serie histórica, que se sigue calculando.",
      "Hasta septiembre de 2026 pesó el 20% de diseño de la dimensión del Poder Judicial (25% efectivo, con la judicialización suspendida).",
    ],
    limitaciones: [
      "El signo es una hipótesis del monitor: una menor tasa de resolución aporta más puntaje como aproximación a menor fricción judicial. El cociente no mide la duración de los expedientes, su efecto sobre políticas ni el sentido de las decisiones; por sí solo no demuestra ventaja para el Gobierno.",
      "Cuenta expedientes, no su peso. Una causa que define una política y una queja de trámite cuentan igual.",
      "Los años por encima de cien por ciento son años de descarga de atraso acumulado, no de mayor productividad instantánea.",
      "Es anual. No sirve para leer el pulso de un mes.",
    ],
    faltantes: "Si el anuario no está disponible, se mantiene el último valor publicado, señalado como desactualizado. Desde octubre de 2026 no integra el índice, así que su falta no afecta a la dimensión.",
    revisiones: "La fuente puede corregir cifras de años anteriores al publicar el anuario siguiente.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Sale del índice político: mide cuántos expedientes resuelve la Corte sobre los que le entran, es decir la eficiencia de la Justicia, no al Poder Ejecutivo. Se sigue calculando y su serie se conserva. La dimensión del Poder Judicial queda con la cobertura de cargos de juez y pasa de 57,1 a 62,0; el índice político, de 71,6 a 72,4.", adr: "0374" },
      { fecha: "2026-09-08", cambio: "Se presenta como tasa de resolución: el cociente anual de expedientes resueltos e ingresados no mide duración judicial ni demuestra ventaja para el Gobierno. Se conserva el cálculo y se explicita la hipótesis del signo.", adr: "0281" },
      { fecha: "2026-07-31", cambio: "Entra al índice. El veredicto anterior lo daba por imposible por falta de fecha de inicio de causa; la corrección encontró que el anuario publica ingresos y resueltos por año, que es lo que el indicador necesita." },
    ],
  },

  paralisis_denuncias: {
    tipo: "indicador",
    id: "paralisis_denuncias",
    cinturon: "politica",
    rezago: "Depende de cuándo el Consejo publica la nota de cada sesión, en general dentro de las semanas siguientes.",
    fuente: {
      organismo: "Consejo de la Magistratura de la Nación",
      operacion: "Archivo de notas de prensa de las comisiones de Acusación y de Disciplina",
      serie: "Sesiones documentadas de cada comisión desde su separación, en 2022",
      url: "https://www.consejomagistratura.gov.ar",
      acceso: "Automático sobre el archivo público de notas.",
    },
    transformaciones: [
      "Se cuenta cada sesión documentada de ambas comisiones en la ventana de doce meses calendario terminada en el mes informado, tenga o no un número en la URL. El último mes está abierto hasta su cierre: al 8 de septiembre de 2026, la ventana comienza el 1 de octubre de 2025. Incluye sesiones ordinarias, extraordinarias y reuniones publicadas junto o en forma conjunta con otras comisiones. Fecha de publicación y comisión forman la clave de deduplicación.",
      "Las audiencias testimoniales o del artículo 20 y las noticias del Jurado de Enjuiciamiento no cuentan: son actos de una causa o de otro órgano, no sesiones de comisión.",
      "Se suman las dos comisiones. Cada una por separado sesiona pocas veces al año, y una serie construida sobre una sola quedaría dominada por el ruido de un evento aislado.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 2", puntaje: 100 },
        { banda: "2 – 4", puntaje: 85 },
        { banda: "4 – 6", puntaje: 65 },
        { banda: "6 – 9", puntaje: 40 },
        { banda: "> 9", puntaje: 10 },
      ],
      puntos: [[2, 100], [3, 85], [5, 65], [7, 40], [9, 10]],
      unidadCorta: "sesiones (12 meses)",
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice político: el control sobre los jueces lo ejerce el Consejo de la Magistratura, no el Poder Ejecutivo. La tabla de arriba es la escala con la que puntuaba hasta entonces, y se conserva para leer la serie histórica, que se sigue calculando.",
      "Hasta septiembre de 2026 pesó el 20% de diseño de la dimensión del Poder Judicial (25% efectivo, con la judicialización suspendida).",
    ],
    limitaciones: [
      "Cuenta que la comisión se reúna, resuelva o no. Una nota cuyo título destaca un dictamen sigue contando si el cuerpo documenta que la decisión se tomó en sesión.",
      "Suma las dos comisiones sin distinguir el contenido ni el resultado de sus decisiones. Ambas publican actuaciones: la cantidad de reuniones no demuestra paralización de denuncias, ausencia de sanciones ni protección del gobierno.",
      "Depende de que el Consejo publique la nota de cada sesión. Una sesión sin nota es invisible para el indicador.",
      "Usa la fecha de publicación de la nota. Si ésta difiere de la fecha de reunión, puede desplazar el evento de mes; tampoco equivale a un inventario certificado de actas. El mes todavía abierto puede aumentar antes de cerrar.",
    ],
    faltantes: "Si el archivo no se puede leer, se mantiene el último valor disponible, señalado como desactualizado. Desde octubre de 2026 no integra el índice, así que su falta no afecta a la dimensión.",
    revisiones: "Una nota publicada con retraso puede sumar una sesión a meses ya informados.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Sale del índice político: cuenta las sesiones de las comisiones de Acusación y Disciplina del Consejo de la Magistratura, que es el control sobre los jueces, no algo que haga el Poder Ejecutivo. Se sigue calculando y su serie se conserva. La dimensión del Poder Judicial queda con la cobertura de cargos de juez y pasa de 57,1 a 62,0; el índice político, de 71,6 a 72,4.", adr: "0374" },
      { fecha: "2026-09-08", cambio: "El cotejo del archivo original corrobora 13 sesiones publicadas desde octubre de 2025. Se explicita el mes abierto y la fecha editorial, y se retira la afirmación desactualizada de que Disciplina no publicó acciones. No cambia el conteo ni el puntaje." },
      { fecha: "2026-08-26", cambio: "Se corrige el universo: el número del slug deja de ser requisito. Entran las sesiones con título sustantivo, extraordinarias y publicadas junto con otras comisiones; se deduplican por fecha y comisión y se excluyen audiencias y noticias del Jurado." },
      { fecha: "2026-07-31", cambio: "Entra al índice midiendo las sesiones de ambas comisiones. Con el criterio entonces vigente —sólo slugs numerados— se descartó medir únicamente Disciplina por la escasez de eventos; ese universo fue corregido el 26 de agosto." },
    ],
  },

  emae_difusion: {
    tipo: "indicador",
    id: "emae_difusion",
    cinturon: "macro",
    rezago: "Se publica junto con el estimador mensual de actividad económica (EMAE) agregado, hacia fines del segundo mes siguiente al de referencia (unos 2 meses). La apertura sectorial sale el mismo día que el nivel general, de modo que este indicador no agrega rezago sobre el que ya tiene la dimensión.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "EMAE — Estimador Mensual de Actividad Económica, apertura sectorial (índices por sector, base 2004)",
      serie: "Catálogo API-INDEC · estimador mensual de actividad económica por sectores (los 15 sectores, códigos A a O)",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-9-48",
      acceso: "Automático: API del propio INDEC (Catálogo API-INDEC), con token. Si no responde, la copia de la API de series de tiempo de datos.gob.ar, que llega un mes más tarde.",
    },
    transformaciones: [
      "Para cada uno de los quince sectores se calcula la variación contra el mismo mes del año anterior, sobre el índice original.",
      "Se cuenta cuántos sectores tienen variación positiva y se expresa como porcentaje del total.",
      "Un mes sólo se publica si los quince sectores tienen dato: una difusión calculada sobre doce sectores no sería comparable con una calculada sobre quince.",
    ],
    anclas: {
      bandas: [
        { banda: "> 90 (14-15 sectores)", puntaje: 100 },
        { banda: "70 – 90 (11-13 sectores)", puntaje: 80 },
        { banda: "50 – 70 (8-10 sectores)", puntaje: 60 },
        { banda: "30 – 50 (5-7 sectores)", puntaje: 35 },
        { banda: "≤ 30 (0-4 sectores)", puntaje: 10 },
      ],
      puntos: [[30, 10], [40, 35], [60, 60], [80, 80], [90, 100]],
      unidadCorta: "% sectores",
    },
    limitaciones: [
      "Todos los sectores pesan igual: un mes en que crece la pesca cuenta lo mismo que uno en que crece la industria manufacturera, que es varias veces mayor. Ponderar por participación daría una lectura distinta y exigiría una fuente adicional de estructura sectorial.",
      "Sólo mira el signo de la variación, no su magnitud: un sector que crece 0,1% y otro que crece 15% cuentan igual. Es lo que hace al indicador robusto —no lo mueve un valor extremo— y a la vez lo que le impide distinguir un crecimiento débil de uno fuerte, que es lo que mide el EMAE agregado.",
      "Comparte fuente con el EMAE agregado, con el que correlaciona 0,84 en niveles a lo largo de 257 meses. Aporta señal propia sobre todo cuando el agregado está cerca de cero: en mayo de 2026 la actividad varió 0,2% y la difusión mostró que sólo ocho de quince sectores crecían.",
      "Los sectores del EMAE son quince categorías amplias; una de ellas, la industria manufacturera, agrupa por sí sola actividades muy distintas entre sí.",
    ],
    faltantes: "Si el dato falta, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el peso se redistribuye entre los otros indicadores de la dimensión.",
    revisiones: "El INDEC revisa las series sectoriales hacia atrás junto con el EMAE agregado; el informe regenera la serie completa en cada actualización, de modo que una revisión puede cambiar retroactivamente el conteo de un mes ya publicado.",
    cambios: [
      { fecha: "2026-07-25", cambio: "Entra al índice con 20% de la dimensión de actividad, tomado del peso del EMAE agregado. La serie se reconstruyó completa desde 2005." },
      { fecha: "2026-10-16", cambio: "Desde el 16 de octubre de 2026 la dimensión pasa a llamarse «Actividad e inversión» (23% del índice macroeconómico) y suma la inversión física con 30%. Su peso dentro de la dimensión baja de 17,6% a 12,3%; en el índice sube de 1,9% a 2,8%. Esas cifras son las del 16 de octubre de 2026: desde que salió la recaudación del impuesto al valor agregado y del impuesto al cheque el peso vigente es el que publica la tarjeta." },
      { fecha: "2026-11-02", cambio: "Los quince sectores pasan a leerse de la API del propio INDEC en lugar de la copia de datos.gob.ar, que llegaba un mes tarde: el 2 de noviembre de 2026 la copia terminaba en julio y el INDEC ya había publicado agosto. Son las mismas series, con la revisión que el INDEC publicó con agosto.", adr: "0417" },
    ],
  },

  ipi_manufacturero: {
    tipo: "indicador",
    id: "ipi_manufacturero",
    cinturon: "macro",
    rezago: "El Instituto Nacional de Estadística y Censos (INDEC) publica el índice de producción industrial (IPI) hacia el inicio del segundo mes posterior al de referencia, antes que el estimador mensual de actividad económica (EMAE) del mismo período. La ganancia de frescura es real pero acotada: como el indicador promedia tres meses, su centro de masa queda un mes atrás del último dato, de modo que incorpora el mes más reciente con un tercio del peso en lugar de reflejarlo por completo.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "IPI manufacturero — Índice de Producción Industrial, nivel general, serie original (base 2004 = 100)",
      serie: "Planilla sh_ipi_manufacturero_<año>.xls, Cuadro 1, serie original; identificador histórico 453.1_SERIE_ORIGNAL_0_0_14_46",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-6-14",
      acceso: "Automático: descubre el enlace a la planilla anual vigente desde la página oficial de la operación. Usa niveles originales a precisión completa y exige meses consecutivos.",
    },
    transformaciones: [
      "Se calcula la variación interanual del nivel general contra el mismo mes del año anterior.",
      "Se promedian los últimos tres meses de esa variación. El suavizado no es cosmético: la variación interanual del IPI original salta hasta nueve puntos porcentuales de un mes al siguiente por feriados móviles, cantidad de días hábiles y paradas de planta. El promedio de tres meses reduce el desvío de los cambios mensuales de 6,2 a 2,5 puntos con un mes de rezago efectivo respecto de la observación más reciente.",
    ],
    anclas: {
      bandas: [
        { banda: "> 5", puntaje: 100 },
        { banda: "3 – 5", puntaje: 80 },
        { banda: "0 – 3", puntaje: 60 },
        { banda: "−2 – 0", puntaje: 40 },
        { banda: "−5 – −2", puntaje: 20 },
        { banda: "≤ −5", puntaje: 5 },
      ],
      puntos: [[-5, 5], [-3.5, 20], [-1, 40], [1.5, 60], [4, 80], [5, 100]],
      unidadCorta: "% interanual",
    },
    dobleUso: "Usa las mismas bandas que el EMAE, deliberadamente y con una consecuencia que conviene declarar: sobre la historia disponible, un mes mediano del índice industrial puntúa 39 y uno del estimador de actividad agregada puntúa 71. La brecha no es un defecto de calibración sino desempeño real —la industria argentina creció menos que el conjunto de la economía durante el período—, y ensanchar las bandas para cerrarla borraría esa señal. El arrastre que produce se compensa limitando su peso dentro de la dimensión, no retocando las anclas.",
    limitaciones: [
      "Mide sólo la industria manufacturera, alrededor de un sexto del producto: no es una medida de actividad agregada y no reemplaza al EMAE, lo acompaña.",
      "El EMAE ya incluye a la industria manufacturera, así que este indicador no aporta un sector nuevo sino una segunda medición del mismo: su función es que la dimensión no dependa de un único dato, no ampliar la cobertura.",
      "Tres de los cuatro indicadores de la dimensión los publica el INDEC, y dos de ellos salen de la misma operación EMAE. La redundancia cubre el riesgo de que falte o se revise una serie, no el de que el organismo cambie de metodología: en ese caso se moverían todos juntos.",
      "El promedio de tres meses amortigua los cambios de nivel: un quiebre brusco tarda dos o tres meses en verse completo.",
      "La serie es original, no desestacionalizada; la comparación interanual absorbe la estacionalidad pero no los efectos de calendario, que el suavizado atenúa sin eliminar.",
      "El INDEC revisa el índice hacia atrás con cada publicación.",
    ],
    faltantes: "Si el dato falta, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, la dimensión queda con el EMAE y su difusión sectorial, y los pesos se renormalizan.",
    revisiones: "La fuente revisa la serie; el informe la regenera completa en cada actualización y puntúa siempre el último dato publicado, sin proyecciones propias.",
    cambios: [
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Producción industrial (frente a un año atrás)», sin siglas. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "El índice de producción industrial y el indicador sintético de la actividad de la construcción se leen de las planillas originales vigentes; tarjeta e historia absorben julio y las revisiones anteriores sin depender del atraso de la API.", adr: "0299" },
      { fecha: "2026-07-18", cambio: "Alta del indicador como segunda señal de actividad junto al EMAE, tras una auditoría de consistencia que señaló que el 11% del índice colgaba de un único dato." },
      { fecha: "2026-07-18", cambio: "Su peso baja de 35% a 20% de la dimensión: al ser la industria parte del propio estimador agregado, el reparto anterior dejaba a la dimensión con casi la mitad de su exposición en un solo sector." },
      { fecha: "2026-10-16", cambio: "Desde el 16 de octubre de 2026 la dimensión pasa a llamarse «Actividad e inversión» (23% del índice macroeconómico) y suma la inversión física con 30%. Su peso dentro de la dimensión baja de 17,6% a 12,3%; en el índice sube de 1,9% a 2,8%. La proporción 80/20 entre el EMAE y la industria no cambia. Esas cifras son las del 16 de octubre de 2026: desde que salió la recaudación del impuesto al valor agregado y del impuesto al cheque el peso vigente es el que publica la tarjeta." },
    ],
  },


  saldo_comercial_12m: {
    tipo: "indicador",
    id: "saldo_comercial_12m",
    cinturon: "macro",
    rezago: "El cuadro original del Intercambio Comercial Argentino (ICA) se publica durante el mes siguiente al dato; la API histórica puede incorporarlo después.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "ICA — Intercambio Comercial Argentino: exportaciones e importaciones totales mensuales, en millones de dólares",
      serie: "Cuadro 1 del ICA vigente, series originales; historia de 74.3_IET_0_M_16 (exportaciones) y 74.3_IIT_0_M_25 (importaciones)",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-2-40",
      acceso: "Automático: se descubre la planilla vigente desde el catálogo INDEC y se completa la historia de la API; la tarjeta y el gráfico comparten esa serie.",
    },
    transformaciones: [
      "Saldo acumulado de 12 meses: suma de exportaciones menos suma de importaciones de doce meses consecutivos, comunes a ambas series, sin redondear cada mes antes de sumar. La composición compara esa ventana con los doce meses anteriores y exige 24 meses consecutivos.",
      "El saldo se expresa como porcentaje del comercio de la misma ventana (exportaciones más importaciones): así un mismo resultado se compara entre años con volúmenes de comercio muy distintos. El monto en millones de dólares se muestra en el detalle de la tarjeta.",
      "El acumulado anual elimina la estacionalidad energética y sojera.",
      "La escala se centra en el equilibrio (0 → 50) y corta en uno, uno y medio y dos desvíos del saldo como porcentaje del comercio de enero de 2004 a noviembre de 2023, antes del mandato. Los cortes quedan congelados.",
      "Regla automática declarada: si hay un superávit relevante (más de 3 % del comercio) pero se explica más por una caída de importaciones que por un aumento de exportaciones (contracción de la demanda interna, no éxito exportador), el puntaje se interpola hacia un piso de 60 en proporción a cuánto domina esa caída, sin un corte brusco apenas se cruza el umbral. La justificación se genera a partir de los números de cada actualización.",
    ],
    anclas: {
      bandas: [
        { banda: "> 17", puntaje: 85 },
        { banda: "12,7 – 17", puntaje: 75 },
        { banda: "8,5 – 12,7", puntaje: 60 },
        { banda: "−8,5 – 8,5", puntaje: 50 },
        { banda: "−17 – −8,5", puntaje: 30 },
        { banda: "≤ −17", puntaje: 10 },
      ],
      puntos: [[-17, 10], [-12.75, 30], [0, 50], [10.6, 60], [14.85, 75], [17, 85]],
      unidadCorta: "% del comercio (12 meses)",
    },
    dobleUso: "Las mismas series del ICA son insumo de la alícuota de apertura comercial (cinturón gestión), y la subserie de bienes de capital importados alimenta la inversión física.",
    limitaciones: [
      "Mide sólo el intercambio de BIENES. Quedan afuera los servicios, los intereses de la deuda y las utilidades giradas al exterior, que pueden drenar dólares por una suma grande: un saldo comercial con superávit puede convivir con una cuenta corriente —que sí los incluye— en déficit. Un superávit comercial no equivale, por sí solo, a que el sector externo genere los dólares que el programa necesita. La cuenta corriente (acumulado de cuatro trimestres) se publica junto a este indicador en el gráfico, como contexto: la diferencia entre las dos series es la lectura que importa.",
      "El acumulado de 12 meses suaviza a costa de reactividad: un vuelco del frente comercial tarda meses en reflejarse por completo.",
      "El máximo alcanzable de la escala es 85, no 100: diseño del documento institucional.",
      "Como proporción del comercio, el mismo saldo en dólares puntúa menos cuando el comercio crece. Es a propósito: mide el resultado relativo al tamaño del intercambio, no el monto.",
      "Los datos del ICA son provisorios y se revisan; la serie regenerada por actualización los absorbe.",
    ],
    faltantes: "Si falla el catálogo o la planilla, se conserva el último cuadro validado con advertencia. Sin una ventana íntegra se conserva la tarjeta anterior mediante el caché general; no se publica una suma parcial ni una serie de saldo mucho más vieja como si estuviera actualizada.",
    revisiones: "La fuente revisa provisorios; el informe re-descarga la serie completa en cada actualización.",
    cambios: [
      { fecha: "2026-11-01", cambio: "La regla que descuenta el superávit explicado sobre todo por la caída de importaciones se aplicaba en la tarjeta y no en la serie histórica del índice. Ahora las dos usan la misma función, y la corrida guarda exportaciones e importaciones acumuladas de doce meses para poder aplicarla hacia atrás.", adr: "0416" },
      { fecha: "2026-10-28", cambio: "Las reservas netas salen del sector externo hacia la estabilidad monetaria: el sector externo queda con este indicador y el cruce del tipo de cambio real con los términos del intercambio. Su peso en el índice macroeconómico no cambia.", adr: "0409" },
      { fecha: "2026-10-28", cambio: "Pasa a medirse como porcentaje del comercio (exportaciones más importaciones de los mismos 12 meses), no en millones de dólares, y la escala corta en desvíos de su historia de 2004-2023 con el equilibrio en 50 y el techo de 85. El monto en dólares queda en el detalle y en el gráfico, junto a la cuenta corriente. El umbral de superávit relevante de la regla automática pasa de 5.000 millones de dólares a 3 % del comercio. Con septiembre de 2026 (15,11 % del comercio, 26.472 millones) el puntaje pasa de 85 a 76,2.", adr: "0404" },
      { fecha: "2026-10-28", cambio: "La tabla de colores separa el rojo (déficit mayor a 12.500 millones) del naranja, que se mostraban fusionados por un error del motor. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-10-27", cambio: "Pasa de la dimensión «Viabilidad fiscal-comercial» al «Sector externo», junto con las reservas y el cruce del tipo de cambio real con los términos del intercambio. Su peso en el índice macroeconómico no cambia (4,8 %).", adr: "0387" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Saldo comercial (últimos 12 meses)». No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "El cuadro oficial vigente completa la API histórica rezagada. La tarjeta y las series comparten origen y se exigen ventanas consecutivas; se conserva el último cuadro validado ante fallos del portal." },
      { fecha: "2026-07-18", cambio: "Se declara la limitación de cobertura y se publica la cuenta corriente junto a este indicador: el saldo de bienes puede marcar superávit mientras el sector externo en conjunto drena dólares." },
      { fecha: "2026-06", cambio: "En el índice desde la paramétrica original, calculado por las series de exportaciones e importaciones del ICA (frescas a unos 2 meses) en lugar de la serie de saldo directa (unos 14 meses de rezago), con la regla de superávit por contracción automatizada." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-04", cambio: "La serie del gráfico pasó del saldo mensual al acumulado móvil de 12 meses — la métrica del titular." },
      { fecha: "2026-07-15", cambio: "La regla automática de superávit por contracción dejó de rebajar de golpe a 60 puntos: ahora interpola hacia ese mismo piso según cuánto de la mejora del saldo se explica por la caída de importaciones." },
    ],
  },

  actividad_tributaria: {
    tipo: "indicador",
    id: "actividad_tributaria",
    cinturon: "macro",
    rezago: "Es la lectura fiscal más fresca: Hacienda informa el impuesto al valor agregado (IVA) y el impuesto al cheque de un mes dentro del mes siguiente.",
    fuente: {
      organismo: "Secretaría de Hacienda / Agencia de Recaudación y Control Aduanero (ARCA), con el índice de precios al consumidor del Instituto Nacional de Estadística y Censos (INDEC) como deflactor",
      operacion: "Impuesto al valor agregado que cobra la Dirección General Impositiva e impuesto a los créditos y débitos bancarios (impuesto al cheque), dos componentes de la recaudación, llevados a pesos constantes",
      serie: "142.3_IVA_D_2001_M_7 (impuesto al valor agregado) y 142.3_CREDI_2001_M_24 (impuesto al cheque), vía datos.gob.ar; índice de precios al consumidor nacional como deflactor",
      url: "https://www.afip.gob.ar/institucional/estudios/",
      acceso: "Automático: API pública de series de tiempo de datos.gob.ar y, para el último mes, cuadro mensual de recaudación de Economía.",
    },
    transformaciones: [
      "Cada serie se lleva a variación interanual real: el monto nominal contra el mismo mes del año anterior, deflactado por el índice de precios del mismo período.",
      "Las dos variaciones se promedian con 0,6 para el impuesto al valor agregado y 0,4 para el cheque. El impuesto al valor agregado pesa más porque sigue de cerca el consumo interno; el cheque grava toda transacción bancaria y además capta bancarización.",
    ],
    anclas: {
      bandas: [
        { banda: "> 21,4", puntaje: 100 },
        { banda: "10,7 – 21,4", puntaje: 85 },
        { banda: "0 – 10,7", puntaje: 65 },
        { banda: "−10,7 – 0", puntaje: 45 },
        { banda: "−21,4 – −10,7", puntaje: 25 },
        { banda: "≤ −21,4", puntaje: 10 },
      ],
      puntos: [[-21.4, 10], [-16.05, 25], [-5.35, 45], [5.35, 65], [16.05, 85], [21.4, 100]],
      unidadCorta: "% i.a. real",
    },
    dobleUso: "Comparte materia prima con la recaudación de la misma dimensión: el impuesto al valor agregado y el cheque son entre el 30% y el 62% del agregado de la Dirección General Impositiva que ahí puntúa. El solapamiento es menor de lo que sugiere ese porcentaje, porque la recaudación puntúa un nivel desestacionalizado y no la variación interanual: la correlación entre las dos lecturas es de 0,28 en 45 meses. Por eso pesa menos que la recaudación dentro de la dimensión.",
    limitaciones: [
      "Ninguna de las dos series mide actividad de forma directa: la recaudación responde también a evasión, cambios de alícuota, anticipos y vencimientos trasladados, y el cheque a cuántos pagos pasan por los bancos.",
      "Los cortes salen de la historia anterior al Gobierno, de diciembre de 2017 a noviembre de 2023 (72 meses): centro en cero y uno y dos desvíos (10,7 puntos). Antes de 2017 no hay índice de precios nacional comparable para deflactar.",
      "Un cambio impositivo puro (alícuota, moratoria) puede moverla junto con la recaudación sin que haya cambiado la actividad.",
    ],
    faltantes: "Si falta cualquiera de las dos series o el índice de precios del mes, ese mes no se calcula y el indicador conserva el último valor disponible, señalado como desactualizado.",
    revisiones: "Las dos fuentes pueden revisar meses ya publicados; la serie se recalcula completa en cada actualización.",
    cambios: [
      { fecha: "2027-01-02", cambio: "La recaudación del último mes sale del cuadro que Economía publica el primer día hábil del mes siguiente; la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. En los meses que tienen las dos fuentes los números coinciden. Con eso entra noviembre de 2026.", adr: "0461" },
      { fecha: "2026-11-03", cambio: "Vuelve al índice macroeconómico, esta vez en la dimensión de cuentas fiscales y no en la de actividad: pesa 20% de la dimensión, con el resultado primario en 50% y la recaudación en 30%. Los cortes pasan a salir de la historia anterior al Gobierno (centro en cero, uno y dos desvíos de 10,7 puntos); los anteriores (±5 y ±10) se habían fijado sobre 2017-2026, mandato incluido.", adr: "0421" },
      { fecha: "2026-10-26", cambio: "Sale del índice por repetir la lectura del estimador mensual de actividad económica dentro de la dimensión de actividad. Se sigue calculando.", adr: "0368" },
      { fecha: "2026-09-16", cambio: "Alta del indicador en la dimensión de actividad, como la lectura de actividad que se publica antes.", adr: "0329" },
    ],
  },

  recaudacion: {
    tipo: "indicador",
    id: "recaudacion",
    cinturon: "macro",
    rezago: "Las dos fuentes publican en los primeros días del mes siguiente, y el indicador espera el índice de precios que lleva las cifras a pesos constantes: el último punto es el del último mes con inflación publicada.",
    fuente: {
      organismo: "Secretaría de Hacienda (dato primario de la Agencia de Recaudación y Control Aduanero [ARCA]) y Comisión Arbitral del Convenio Multilateral; deflactor: Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Recaudación mensual de la Dirección General Impositiva (impuestos internos) más la de los sistemas de la Comisión Arbitral —Ingresos Brutos de los contribuyentes de Convenio Multilateral y sus regímenes de retención—, en pesos corrientes, llevadas a pesos constantes con el índice de precios",
      serie: "172.3_SOTAL_DDGI_M_0_0_12 + IPC 148.3_INIVELNAL_DICI_M_26 (API de datos.gob.ar) + gacetilla mensual de recaudación de la Comisión Arbitral. Descomposición (no puntúa): impuesto al valor agregado 142.3_IVA_D_2001_M_7 y créditos/débitos bancarios 142.3_CREDI_2001_M_24 —dos de los propios componentes del agregado DGI—, mismo IPC como deflactor.",
      url: "https://www.afip.gob.ar/institucional/estudios/",
      acceso: "Automático. La parte nacional sale de la interfaz pública de series de tiempo y, para el último mes, del cuadro mensual de recaudación de Economía. La provincial se lee de la gacetilla mensual en PDF: los nombres de archivo no siguen un patrón fijo, así que se recorre el listado publicado en lugar de construir la dirección, y cada informe se procesa una sola vez y queda guardado.",
    },
    transformaciones: [
      "Se mide la recaudación de la Dirección General Impositiva —el impuesto al valor agregado doméstico, Ganancias, créditos y débitos, internos— y no la total. Quedan afuera la recaudación aduanera y los aportes a la seguridad social. La apertura oficial es exacta: las tres partes suman el total.",
      "Se le suma, en nivel, la recaudación de los seis sistemas de la Comisión Arbitral. Sobre el total medido, la parte provincial aporta alrededor de un sexto.",
      "El resultado se lleva a pesos constantes con el índice de precios y se divide por el promedio del cuarto trimestre de 2023, que vale 100: la lectura es cuánta base imponible real queda respecto del punto de partida.",
      "Se corrige la estacionalidad, que es grande: sin corregir, la diferencia entre el mes calendario más alto y el más bajo llega a treinta puntos del índice. El factor de cada mes es el cociente entre ese mes y la tendencia de doce meses centrada, promediado por mes calendario y normalizado para no alterar el nivel. Mayo y junio concentran recaudación —vencimientos y aguinaldo— y marzo es el piso. Corregida, la estacionalidad remanente baja a tres puntos.",
      "La parte provincial de 2022 no se publica como informe mensual y se reconstruye desde la variación interanual que informa cada gacetilla de 2023. La reconstrucción se controla contra el acumulado anual, deducido por separado: los dos caminos coinciden salvo redondeo.",
      "Se descompone el agregado en la porción ligada a actividad económica y el resto: el impuesto al valor agregado (IVA) y los créditos y débitos bancarios (impuesto al cheque) son, por definición, dos de los propios componentes del agregado de la Dirección General Impositiva (DGI), no una fuente distinta. Se comparan en variación interanual real, con el mismo índice de precios como deflactor. No cambian el puntaje: sirven para leer si un movimiento del agregado vino de esa porción o del resto —Ganancias, Ingresos Brutos del Convenio Multilateral, cambios normativos, anticipos; la aduana no integra el agregado—, y para no sobreponderar el efecto estacional.",
    ],
    anclas: {
      bandas: [
        { banda: "> 110", puntaje: 100 },
        { banda: "100 – 110", puntaje: 85 },
        { banda: "90 – 100", puntaje: 60 },
        { banda: "80 – 90", puntaje: 35 },
        { banda: "≤ 80", puntaje: 10 },
      ],
      puntos: [[80, 10], [85, 35], [95, 60], [105, 85], [110, 100]],
      unidadCorta: "base 100 = 4º trimestre de 2023",
    },
    dobleUso: "El impuesto al valor agregado y los créditos/débitos bancarios (impuesto al cheque) son dos componentes de este agregado y la tarjeta publica su descomposición. Hasta octubre de 2026 puntuaban además por separado en la dimensión de actividad; salieron del índice por repetir la lectura del estimador mensual de actividad económica (EMAE).",
    limitaciones: [
      "La parte provincial NO es la recaudación provincial total: son los Ingresos Brutos de los contribuyentes que operan en varias provincias, más los regímenes de retención y percepción. Cada provincia recauda además de sus contribuyentes puramente locales, y eso no pasa por este circuito. Es una porción grande y homogénea de la base imponible provincial, no su universo.",
      "Al medir el nivel mes a mes en lugar de la variación contra el año anterior, el indicador es más nervioso: un mes puede moverlo varios puntos. Es el precio de no diluir la señal en una ventana de doce meses, y se acepta a cambio de que un giro se vea cuando ocurre y no a lo largo del año siguiente.",
      "Es una aproximación a la base imponible a partir de ingresos cobrados, no una medición directa de operaciones gravadas. La corrección estacional no elimina traslados excepcionales de vencimientos, pagos atrasados ni reasignaciones de saldos entre impuestos. ARCA identificó esos factores en julio de 2026; la suba mensual no puede atribuirse íntegramente a actividad o formalización.",
      "Los factores que corrigen la estacionalidad se estiman con la propia serie, que todavía tiene tres o cuatro observaciones por mes calendario. Al acumularse meses los factores se recalculan, de modo que los puntos ya publicados pueden moverse algo.",
      "Mide INGRESOS, no resultado fiscal: ni siquiera midiendo sólo los impuestos internos la recaudación dice por sí sola si las cuentas del Estado cierran. Por eso la dimensión incorporó el resultado primario, y este indicador se lee como lo que es: una señal de actividad y formalidad de la base imponible.",
      "Excluir la aduana resuelve el caso más grande de política tributaria contaminando la lectura, pero no todos: la propia DGI contiene impuestos cuyas alícuotas y mínimos cambiaron en el período, y las provincias también movieron alícuotas de Ingresos Brutos. El indicador no es neutral respecto de las decisiones de gobierno; una medición a legislación constante exigiría modelar cada cambio impositivo y no es reproducible de forma automática.",
      "Los aportes a la seguridad social también son base imponible doméstica y quedan afuera. Siguen su propia dinámica —cayeron en términos reales desde fines de 2025— y mezclarlos habría sumado el mercado laboral a un indicador que quiere medir actividad y formalidad.",
      "Deflactor único (índice de precios nacional), sin deflactor específico de la base imponible ni deflactores provinciales.",
      "Las bandas se fijaron sobre una grilla conceptual —pasos de diez puntos de la base imponible real de la transición— y no sobre la distribución observada. La serie publicada (ver el gráfico de la tarjeta) no recorre toda la grilla, así que la banda más baja describe una situación posible y no una observada.",
      "El impuesto al valor agregado y el impuesto al cheque son, ellos mismos, dos de los componentes del agregado DGI —no una fuente independiente que lo confirme o lo contradiga— y tampoco miden actividad de forma directa: la recaudación de un impuesto responde también a la evasión, a cambios de alícuota y a anticipos, y el impuesto al cheque además capta bancarización —más o menos operaciones por transferencia— y no sólo producto. Que coincidan en el sentido con el agregado no prueba causalidad; que diverjan tampoco aísla la causa: un cambio de alícuota del cheque o un vaivén de Ganancias (que no entra en esta descomposición) puede producir la misma divergencia que un problema de actividad real.",
    ],
    faltantes: "Si falta la gacetilla provincial de un mes, ese mes no entra y el indicador mantiene el último punto disponible, señalado como desactualizado. Sin ventana suficiente para corregir estacionalidad, el indicador no publica y el resultado primario explica solo la dimensión de cuentas fiscales. Si el impuesto al valor agregado o el impuesto al cheque se retrasan hasta tres meses respecto de la tarjeta, la descomposición se publica igual pero declarando el desfasaje (\"dato de tal mes, N meses más viejo que la tarjeta\"); más allá de tres meses de atraso, la descomposición queda ausente del detalle. En cualquier caso el indicador publica igual: no es un insumo del puntaje.",
    revisiones: "Los puntos históricos del indicador pueden cambiar por nuevas versiones de los insumos y porque los factores estacionales se recalculan al acumular meses. La reconstrucción de la parte provincial de 2022 está controlada contra el acumulado anual deducido por separado.",
    cambios: [
      { fecha: "2027-01-02", cambio: "La recaudación del último mes sale del cuadro que Economía publica el primer día hábil del mes siguiente; la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. En los meses que tienen las dos fuentes los números coinciden. Con eso entra noviembre de 2026.", adr: "0461" },
      { fecha: "2026-11-01", cambio: "El texto de control ya no afirma que el impuesto al valor agregado y el impuesto al cheque fueron juntos «en sentido distinto» cuando sólo uno lo fue: informa el sentido de cada uno por separado. Se sacó la mención a la aduana, que no forma parte de esta base.", adr: "0416" },
      { fecha: "2026-10-27", cambio: "La dimensión «Viabilidad fiscal-comercial» pasa a llamarse «Cuentas fiscales» y se queda con esta y el resultado primario: el saldo comercial se fue al «Sector externo». Su peso en el índice macroeconómico no cambia (7,2 %).", adr: "0387" },
      { fecha: "2026-09-16", cambio: "Se agrega `dobleUso`: esta tarjeta es el lado PESADO (7,2% del índice macroeconómico) del solapamiento con `actividad_tributaria` (1,32%), que ya lo declaraba desde su propia ficha pero no aparecía acá (revisión adversarial).", adr: "0329" },
      { fecha: "2026-09-15", cambio: "Corrige el encuadre del punto anterior: el impuesto al valor agregado y el impuesto al cheque no son un control independiente, son dos de los propios componentes del agregado DGI (entre 30% y 62% del total según el mes). Se renombra a descomposición, se acota a tres meses el retroceso si esas series se retrasan (antes sin límite, con la ficha afirmando lo contrario), se agrega banda muerta para que valores que redondean a 0,0% no marquen divergencia, y se baja la afirmación de que divergir «sí es señal» de algo ajeno a la actividad.", adr: "0321" },
      { fecha: "2026-09-15", cambio: "Suma un control tributario en el detalle (no en el puntaje): la variación interanual real del impuesto al valor agregado y de créditos/débitos bancarios (impuesto al cheque), deflactadas con el mismo índice de precios al consumidor, contra el sentido del agregado. Sirve para distinguir si un movimiento del agregado viene de más o menos actividad o de otro factor —vencimientos trasladados, cambios normativos, reasignaciones— y para no sobreponderar el efecto estacional.", adr: "0318,0319" },
      { fecha: "2026-09-08", cambio: "Tarjeta e historia actualizan las gacetillas de la Comisión Arbitral del Convenio Multilateral antes de calcular. Se rechazan catálogos vacíos, errores HTTP y nuevos PDFs sin conciliación de componentes; se conserva el último mes común con IPC.", adr: "0283" },
      { fecha: "2026-09-08", cambio: "El cotejo original de ARCA y la reconstrucción independiente confirman julio. Se explicita que vencimientos excepcionales y reasignaciones fiscales pueden mover la recaudación aun después del ajuste estacional; no cambia el puntaje." },
      { fecha: "2026-06", cambio: "En el índice desde la paramétrica original, entonces como variación mensual nominal." },
      { fecha: "2026-06-26", cambio: "Pasa a variación interanual real deflactada por IPC: la variación nominal confundía inflación con recaudación." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-04", cambio: "Pasa a promedio móvil de tres meses sobre meses con IPC cerrado; el mes fresco queda como provisorio sin puntuar." },
      { fecha: "2026-07-18", cambio: "Baja del 60% al 30% de la dimensión y se reinterpreta como indicador de actividad y formalidad de la base imponible: la viabilidad fiscal pasa a medirse con el resultado primario, que entra como componente principal." },
      { fecha: "2026-07-25", cambio: "Pasa a medir la recaudación de impuestos internos en lugar de la total, a pedido del editor. Con el total, el indicador venía castigando el recorte de retenciones: durante 2026 la recaudación aduanera cayó entre quince y treinta y siete por ciento real mientras la base imponible doméstica se mantenía estable, de modo que el índice leía como deterioro económico lo que era una decisión de política tributaria. Las bandas no se tocaron: la unidad sigue siendo la variación real y el cero sigue siendo el punto de referencia." },
      { fecha: "2026-07-29", cambio: "Suma los impuestos provinciales del Convenio Multilateral y cambia de métrica: deja la variación contra el mismo mes del año anterior y pasa al nivel de base imponible real desestacionalizada, con el cuarto trimestre de 2023 igual a 100. El motivo es que el dato es mensual y la variación interanual desperdiciaba esa resolución arrastrando la base de hace un año: en junio de 2026 informaba una mejora de tres por ciento contra un 2025 deprimido, mientras el nivel real estaba casi doce por ciento por debajo del punto de partida. Las dos lecturas eran ciertas y la del nivel es la que corresponde a un índice de tensión. La parte provincial agrega información propia y no repite a la nacional: las dos series se mueven en direcciones distintas en dieciocho de veintiocho meses, y eso se verifica también en el sistema de liquidación central, el más estable, de modo que no es un efecto de sistemas que se van incorporando. Las bandas se rehicieron porque no eran traducibles: estaban ancladas al cero de una variación y el punto con significado de un nivel es el 100." },
    ],
  },

  tcrm: {
    tipo: "indicador",
    id: "tcrm",
    cinturon: "macro",
    rezago: "Se publica a diario y su promedio mensual está disponible en los primeros días del mes siguiente.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "ITCRM — Índice de Tipo de Cambio Real Multilateral del BCRA (base 17 de diciembre de 2015 = 100), promedios mensuales",
      serie: "Planilla oficial ITCRMSerie.xlsx (hoja de promedios mensuales)",
      url: "https://www.bcra.gob.ar/PublicacionesEstadisticas/Indices_tipo_cambio_multilateral.asp",
      acceso: "Automático: descarga de la planilla oficial del BCRA.",
    },
    transformaciones: [
      "El puntaje sale de sus umbrales de siempre, calibrados con la historia 1997-2026: 75 o menos da 10, 80 da 35, 90 da 60, 102,5 da 80 y 110 o más da 100, interpolado entre esos puntos. No usa una ventana estadística, para no depender de su punto de arranque: diciembre de 2023 fue el pico de la devaluación y la habría vuelto la referencia de «competitivo».",
      "El sector externo, donde este indicador y el otro comparten un único peso en el índice macroeconómico, no los promedia: los cruza en una matriz de cuatro esquinas sobre sus posiciones de 0 a 1 (posición = puntaje menos 10, dividido 90). Peso competitivo con términos del intercambio altos da 85 (verde); competitivo con términos bajos, 50 (amarillo); apreciado con términos altos, 30 (naranja); apreciado con términos bajos, 10 (rojo). Entre las esquinas se interpola. Cada esquina cae en un color distinto del Monitor; la de 50 queda justo en el borde entre amarillo y naranja, del lado del amarillo.",
      "La matriz es asimétrica a propósito: un peso competitivo con términos bajos puntúa mejor que uno apreciado con términos altos. Con el peso competitivo el ajuste ya ocurrió y la posición se defiende aunque los precios no ayuden; un peso apreciado que se sostiene por buenos precios depende de una variable externa y volátil.",
    ],
    anclas: {
      bandas: [
        { banda: "> 110", puntaje: 100 },
        { banda: "95 – 110", puntaje: 80 },
        { banda: "85 – 95", puntaje: 60 },
        { banda: "75 – 85", puntaje: 35 },
        { banda: "≤ 75", puntaje: 10 },
      ],
      puntos: [[75, 10], [80, 35], [90, 60], [102.5, 80], [110, 100]],
      unidadCorta: "diciembre de 2015 = 100",
    },
    dobleUso: "Los tipos de cambio bilaterales con Brasil y Estados Unidos, de la misma planilla del BCRA, se publican como series de contexto.",
    limitaciones: [
      "Los umbrales y el peso del cruce son operacionalización propia calibrada con la historia 1997-2026: el documento institucional no los define.",
      "Dice si el peso está caro o barato, no si ese nivel se sostiene: para eso está el cruce con los términos del intercambio.",
    ],
    faltantes: "Si la planilla del BCRA no está disponible, se mantiene el último valor, señalado como desactualizado. Sin tipo de cambio real o sin términos del intercambio, el cruce no se calcula y el sector externo se arma con el saldo comercial solo (las reservas están en la estabilidad monetaria desde octubre de 2026).",
    revisiones: "El BCRA puede revisar los ponderadores del índice; la serie se baja completa en cada corrida y las revisiones entran solas.",
    cambios: [
      { fecha: "2026-10-28", cambio: "Las reservas netas salen del sector externo hacia la estabilidad monetaria: el sector externo queda con el saldo comercial y este cruce. Su peso en el índice macroeconómico no cambia.", adr: "0409" },
      { fecha: "2026-10-27", cambio: "Su dimensión «Competitividad externa» se junta con el saldo comercial y las reservas en el «Sector externo». El cruce con los términos del intercambio y su peso en el índice (11 % entre los dos) no cambian.", adr: "0387" },
      { fecha: "2026-10-27", cambio: "Vuelve a ser tarjeta y a puntuar por su cuenta, igual que los términos del intercambio. El cruce de los dos pasa a hacerse en la dimensión de competitividad externa, con la misma matriz: el número de la dimensión no cambia. Con los datos de septiembre de 2026 el tipo de cambio real puntúa 49,7, los términos del intercambio 85,0 y la dimensión 49,8, igual que el compuesto que reemplaza; el índice macroeconómico sigue en 53,9.", adr: "0375" },
      { fecha: "2026-06-27", cambio: "La fuente pasa de la serie del Instituto Nacional de Estadística y Censos (INDEC) (discontinuada en diciembre de 2024, con 18 meses de rezago acumulado) al ITCRM oficial del BCRA. Era un indicador de contexto." },
      { fecha: "2026-06-28", cambio: "Deja de ser contexto y entra al índice como quinta dimensión (competitividad externa)." },
      { fecha: "2026-06-30", cambio: "Peso de la dimensión recortado de 12% a 11% al entrar la dimensión de inversión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Tipo de cambio real (TCRM)» a «Tipo de cambio real». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-10-20", cambio: "La dimensión competitividad externa deja de puntuar el tipo de cambio real solo y pasa a cruzarlo con los términos del intercambio del INDEC en una matriz. El tipo de cambio real dice si el peso está caro o barato; los términos del intercambio, si ese nivel se sostiene. El tipo de cambio real se sigue publicando como serie, pero ya no como tarjeta propia, y conserva sus umbrales de siempre como uno de los dos componentes. El peso de la dimensión no cambia (11%). Con los datos de septiembre de 2026, el tipo de cambio real solo daba 49,7 puntos y el compuesto da 49,8.", adr: "0360" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, la esquina de 50 de la matriz ya no cae en el medio del amarillo sino en su borde con el naranja. No cambian las esquinas ni el puntaje.", adr: "0427" },
    ],
  },

  terminos_intercambio: {
    tipo: "indicador",
    id: "terminos_intercambio",
    cinturon: "macro",
    rezago: "Trimestral, con unas cinco semanas de demora en el INDEC: el tercer trimestre de 2026 (julio a septiembre) salió el 3 de noviembre. La tarjeta muestra el último trimestre publicado y lo nombra.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Índice de términos del intercambio (precios de exportación sobre precios de importación), de los índices de precios y cantidades del comercio exterior, base 2004 = 100, trimestral",
      serie: "Serie 82.2_ITI_2004_T_27 de la API de series de datos.gob.ar, con los trimestres que la API todavía no copió leídos de la planilla del INDEC (sh_indices_comext_04.xls)",
      url: "https://www.indec.gob.ar/Nivel4/Tema/3/2/41",
      acceso: "Automático: API de datos.gob.ar para la historia y planilla trimestral del INDEC para el último trimestre.",
    },
    transformaciones: [
      "El puntaje ubica el índice del último trimestre publicado entre los percentiles de la serie desde el cuarto trimestre de 2023 hasta el segundo de 2026, con saturación fuera de los extremos, en la misma escala de 10 a 100 que el tipo de cambio real: 129,7 → 10; 138,1 → 32,5; 140,4 → 55; 143,63 → 77,5; 148,15 → 100. Los cortes quedan congelados.",
      "El sector externo, donde este indicador y el otro comparten un único peso en el índice macroeconómico, no los promedia: los cruza en una matriz de cuatro esquinas sobre sus posiciones de 0 a 1 (posición = puntaje menos 10, dividido 90). Peso competitivo con términos del intercambio altos da 85 (verde); competitivo con términos bajos, 50 (amarillo); apreciado con términos altos, 30 (naranja); apreciado con términos bajos, 10 (rojo). Entre las esquinas se interpola. Cada esquina cae en un color distinto del Monitor; la de 50 queda justo en el borde entre amarillo y naranja, del lado del amarillo.",
      "Para la serie histórica del cruce, un trimestre cuenta como publicado a partir del tercer mes posterior a su cierre: el segundo trimestre entra en septiembre. No se imputa ni se anticipa con otra serie.",
    ],
    anclas: {
      bandas: [
        { banda: "> 148,15", puntaje: 100 },
        { banda: "143,63 – 148,15", puntaje: 78 },
        { banda: "140,4 – 143,63", puntaje: 55 },
        { banda: "138,1 – 140,4", puntaje: 32 },
        { banda: "≤ 138,1", puntaje: 10 },
      ],
      puntos: [[129.7, 10], [138.1, 32.5], [140.4, 55], [143.63, 77.5], [148.15, 100]],
      unidadCorta: "2004 = 100",
    },
    limitaciones: [
      "La ventana es corta: once trimestres. Los cortes pueden ser inestables y se revisan cuando la serie crezca. Como se calibran contra el período que se está midiendo, son una convención del Monitor y no un umbral externo.",
      "«Altos» y «bajos» son posiciones dentro de la ventana desde fines de 2023, no niveles en abstracto: el cuadrante del cruce toma como altos los trimestres desde la mediana (140,4), y el puntaje usa la posición continua.",
      "Al ser trimestral, se mueve por saltos, una vez cada tres meses.",
    ],
    faltantes: "Si el último trimestre publicado queda más de nueve meses atrás, la serie se considera congelada: la tarjeta conserva el último valor, señalado como desactualizado, y el cruce con el tipo de cambio real no se calcula: el sector externo se arma con el saldo comercial solo (las reservas están en la estabilidad monetaria desde octubre de 2026).",
    revisiones: "El INDEC revisa trimestres anteriores; la serie se baja completa en cada corrida y las revisiones entran solas. Los cortes quedan congelados para que el puntaje de un trimestre sea reproducible.",
    cambios: [
      { fecha: "2026-12-01", cambio: "Los trimestres que la API de datos.gob.ar todavía no copió se leen de la planilla del INDEC. El tercer trimestre de 2026 (143,86) salió en el INDEC el 3-nov y al 1-dic la API seguía en el segundo. En los últimos ocho trimestres las dos fuentes coinciden; si dejan de coincidir, queda la API.", adr: "0445" },
      { fecha: "2026-10-28", cambio: "Las reservas netas salen del sector externo hacia la estabilidad monetaria: el sector externo queda con el saldo comercial y este cruce. Su peso en el índice macroeconómico no cambia.", adr: "0409" },
      { fecha: "2026-10-27", cambio: "Su dimensión «Competitividad externa» se junta con el saldo comercial y las reservas en el «Sector externo». El cruce con el tipo de cambio real y su peso en el índice (11 % entre los dos) no cambian.", adr: "0387" },
      { fecha: "2026-10-27", cambio: "Pasa a ser tarjeta y a puntuar por su cuenta, en la misma escala de 10 a 100 que el tipo de cambio real. Desde el 20 de octubre de 2026 entraba como componente de un compuesto con el tipo de cambio real; el cruce de los dos pasa a hacerse en la dimensión de competitividad externa, con la misma matriz, y el número de la dimensión no cambia. Con el segundo trimestre de 2026 (145,14) puntúa 85,0.", adr: "0375" },
      { fecha: "2026-10-20", cambio: "Entra al índice como componente del cruce con el tipo de cambio real en la dimensión de competitividad externa.", adr: "0360" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, la esquina de 50 de la matriz ya no cae en el medio del amarillo sino en su borde con el naranja. No cambian las esquinas ni el puntaje.", adr: "0427" },
    ],
  },

  rem_ipc_12m: {
    tipo: "indicador",
    id: "rem_ipc_12m",
    cinturon: "macro",
    rezago: "El Banco Central de la República Argentina (BCRA) releva el Relevamiento de Expectativas de Mercado (REM) los últimos días de cada mes y publica los resultados en los primeros días hábiles del mes siguiente.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "REM — Relevamiento de Expectativas de Mercado: mediana de la inflación esperada para los próximos 12 meses",
      serie: "API de Estadísticas Monetarias del BCRA (variable 29)",
      url: "https://www.bcra.gob.ar/PublicacionesEstadisticas/Relevamiento_Expectativas_de_Mercado.asp",
      acceso: "Automático: API pública del BCRA.",
    },
    transformaciones: [
      "El valor publicado en la tarjeta es el nivel anual esperado, tal cual lo releva el BCRA.",
      "Para puntuar se convierte a su equivalente mensual (raíz doceava) y se lee con la misma escala mensual que el índice de precios al consumidor (IPC): expectativas y dato realizado quedan en la misma vara.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 0,5", puntaje: 100 },
        { banda: "0,5 – 1,5", puntaje: 75 },
        { banda: "1,5 – 2,5", puntaje: 50 },
        { banda: "2,5 – 3,5", puntaje: 25 },
        { banda: "> 3,5", puntaje: 10 },
      ],
      puntos: [[0.5, 100], [1, 60], [2, 40], [3, 20], [3.5, 10]],
      unidadCorta: "% mensual equivalente",
      sinEjemplo: true,
    },
    limitaciones: [
      "Es una expectativa (mediana de pronósticos de consultoras y bancos), no un dato realizado: mide credibilidad, no inflación.",
      "La conversión a equivalente mensual supone un ritmo constante a lo largo del año esperado.",
      "La escala vigente es una decisión propia: las bandas absolutas del documento original quedaron miscalibradas para un régimen de desinflación y se reemplazaron, con el cambio documentado.",
    ],
    faltantes: "Si el dato falta, se mantiene el último valor disponible, señalado como desactualizado; sin dato utilizable, el IPC, el desequilibrio monetario, las reservas netas (desde octubre de 2026) y, desde noviembre de 2026, las reservas brutas y el cumplimiento de la meta de reservas del Fondo Monetario Internacional renormalizan entre sí dentro de la dimensión de estabilidad monetaria.",
    revisiones: "El REM publicado no se revisa: cada mes es un relevamiento nuevo.",
    cambios: [
      { fecha: "2026-10-28", cambio: "Las reservas netas se suman a su dimensión, la estabilidad monetaria: si falta este dato, su peso se reparte también con ellas. Su peso en el índice macroeconómico no cambia.", adr: "0409" },
      { fecha: "2026-11-12", cambio: "Sigue a la inflación del mes con el semáforo de cuatro tramos iguales: los puntajes de los cortes pasan a 75, 50 y 25, y los cortes de color no cambian (verde hasta 1 % mensual, 12,7 % anual).", adr: "0427" },
      { fecha: "2026-10-26", cambio: "Sigue la escala nueva de la inflación del mes, sobre el equivalente mensual de la expectativa: verde hasta 1 % mensual (12,7 % anual), amarillo hasta 2 % (26,8 %), naranja hasta 3 % (42,6 %). Con 21,1 % anual (1,61 % por mes) el puntaje pasa de 82,8 a 47,8 y el indicador, de verde a amarillo.", adr: "0367" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Inflación esperada a 12 meses» y cada corte de la escala (en % por mes) lleva entre paréntesis su equivalente anual, la unidad de la tarjeta (12,7 · 26,8 · 42,6 · 79,6 %). No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "El informe separado de sensibilidad aplica la misma conversión anual a mensual que el índice y la web. Se corrige su simulación; el valor y el puntaje del indicador no cambian.", adr: "0289" },
      { fecha: "2026-06", cambio: "En el índice desde la paramétrica original, con bandas absolutas sobre el nivel anual." },
      { fecha: "2026-06-26", cambio: "Pasa a puntuarse por el equivalente mensual con las bandas del IPC, tras descartarse una versión intermedia por brecha contra el ritmo corriente." },
      { fecha: "2026-06-28", cambio: "Su peso interno baja de 50% a 30% de la dimensión al entrar la brecha de crecimiento real entre agregados monetarios." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-13", cambio: "Su peso interno pasa de 30% a 25% al incorporarse una cuarta señal de estabilidad monetaria, hoy medida por la presión de dolarización de carteras." },
    ],
  },

  desequilibrio_monetario: {
    tipo: "indicador",
    id: "desequilibrio_monetario",
    cinturon: "macro",
    rezago: "Se publica para el último mes con los cinco insumos completos. El cierre lo marca la planilla mensual del mercado de cambios, que sale con hasta dos meses de rezago; los agregados monetarios del Banco Central de la República Argentina (BCRA) son diarios.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "M2 transaccional del sector privado (var. 197), billetes y monedas en poder del público (17), depósitos del sector privado no financiero en pesos (100) y en moneda extranjera expresados en pesos (104), y el concepto 03 del Mercado de Cambios",
      url: "https://www.bcra.gob.ar/estadisticas-estandarizadas-sobre-la-evolucion-del-mercado-de-cambios/",
      acceso: "Automático: API monetaria del BCRA y planilla acumulativa del anexo estadístico del mercado de cambios y balance cambiario.",
    },
    transformaciones: [
      "Componente A (stock, composición de la liquidez): el M2 transaccional del sector privado se divide por el M3 ampliado —circulante en poder del público más depósitos privados en pesos más depósitos privados en dólares expresados en pesos— y se expresa en porcentaje. Mide qué proporción de la liquidez privada total sigue en pesos de uso transaccional.",
      "El numerador es la variable 197 del BCRA y no una reconstrucción propia, porque la definición del indicador excluye la vista remunerada de personas jurídicas y esa exclusión no se puede replicar sumando circulante, cuentas corrientes y cajas de ahorro: medido sobre la historia disponible, esa suma corre 22,8% por encima de la 197 en promedio y hasta 57% en un mes.",
      "Componente B (flujo, presión compradora de divisas): compra neta de billetes y divisas sin fines específicos del sector privado no financiero, en millones de dólares, con el sector público excluido. Positivo significa más compra neta. NO identifica dinero fuera del sistema financiero: el BCRA estimó que cerca del 80% de esas compras quedó depositado localmente, y comprar divisas y sacarlas del sistema son dos actos distintos.",
      "Cada componente se convierte en una posición de 0 a 1 interpolando entre los percentiles de su ventana de calibración, con saturación fuera de los extremos. Componente A: 30,6 → 0; 32,05 → 0,25; 32,83 → 0,50; 34,46 → 0,75; 37,65 → 1. Componente B: 1.122 → 0; 1.954 → 0,25; 2.363 → 0,50; 3.644 → 0,75; 6.545 → 1.",
      "Las dos posiciones se cruzan entre las cuatro esquinas de la matriz, expresadas en tensión de 0 a 100: liquidez transaccional alta y poca compra de divisas da 0; menos pesos transaccionales, sin presión compradora da 58,75; presión compradora alta pese a liquidez transaccional alta da 58,75; menos pesos transaccionales y presión compradora alta da 90.",
      "Las dos esquinas cruzadas valen lo mismo. La ficha original las había fijado en 40 y 77,5, apoyada en una inferencia no observable sobre el destino del dinero; como el componente B sólo observa compra de divisas, esa asimetría se quedó sin fundamento y el dato no pudo reponerlo — contra tres referencias externas cada componente sale con el signo invertido en al menos una. Cuando no se puede determinar un orden, no se codifica uno. Lo que se reparte en partes iguales es la misma severidad total que la ficha les había asignado a las dos juntas (40 más 77,5), así que cambia el orden y no el nivel: 58,75 queda por encima de 45, que es donde la matriz se volvería un promedio liso y un componente sano taparía al otro en su peor valor.",
      "La tensión se traduce al índice macroeconómico con anclas explícitas que son su inversión exacta: 0 da 100 y 100 da 0. Las cuatro esquinas caen sobre esa recta, de modo que no hay una segunda escala que se pueda desincronizar de la del cálculo.",
      "Su peso dentro de estabilidad monetaria y el de la dimensión en el índice macroeconómico se ven en la composición del índice. La ficha original pide un peso similar al de los indicadores cambiarios y de reservas: el de este indicador queda al lado del de las reservas del BCRA, que es el comparable. No se tomó el tipo de cambio real como referencia, porque su peso viene de repartir la dimensión de sector externo con otros tres indicadores y no de un juicio sobre su importancia relativa.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 20", puntaje: 100 },
        { banda: "20 – 50", puntaje: 60 },
        { banda: "50 – 80", puntaje: 35 },
        { banda: "> 80", puntaje: 10 },
      ],
      puntos: [[0, 100], [58.75, 41.25], [90, 10], [100, 0]],
      unidadCorta: "puntos de tensión (0–100)",
    },
    dobleUso: "Comparte insumos monetarios con la brecha de crecimiento real entre agregados monetarios y el mismo anexo cambiario que el saldo del mercado de cambios, pero no replica sus cálculos: esa brecha compara el crecimiento real de dos agregados en pesos; este indicador cruza el nivel del cociente entre liquidez transaccional y liquidez ampliada con la compra neta de divisas del sector privado no financiero. Reemplaza a la presión de dolarización de carteras, que tomaba por separado el mismo concepto 03 del anexo; retirarla evita que esa compra neta incidiera dos veces dentro de la dimensión.",
    limitaciones: [
      "La serie arranca en abril de 2025 y no antes. El componente de flujo se puede calcular desde 2003, pero bajo cepo daba prácticamente cero por falta de acceso al dólar, no por confianza: publicarlo hacia atrás haría leer «baja presión compradora» —es decir, verde— justo en los meses de control de cambios.",
      "El componente A se puede calcular desde enero de 2021 y no antes: el M2 transaccional del sector privado no se publica antes de esa fecha, y reconstruirlo con las series sueltas desplazaría el ratio casi nueve puntos porcentuales — por eso no arranca en 2016, como pedía la ficha original.",
      "La ventana con la que se lo CALIBRA, en cambio, es la misma que la del componente B: desde abril de 2025, la apertura del cepo a personas humanas. Es una distinción que importa. Bajo cepo, un ratio alto de pesos transaccionales no mide confianza en el peso: mide que no había otro lugar donde ponerlos, igual que la compra de divisas daba casi cero por falta de acceso y no por tranquilidad. Calibrar contra 2021-2026 mezclaba los dos regímenes, y las distribuciones casi no se tocan: bajo cepo el ratio corría entre 33,1% y 50,0% con una mediana de 40,3%, y en régimen abierto corre entre 30,6% y 37,7% con una mediana de 32,8% — el máximo del régimen abierto queda por debajo de la mediana del cepo. El efecto era que el componente A quedaba pegado a su piso casi todos los meses y el indicador funcionaba, en los hechos, con uno solo de sus dos componentes.",
      "El componente B tiene sólo quince meses de historia bajo el régimen abierto. Los cortes por percentiles deberán revisarse cuando haya más evidencia posterior a la apertura del cepo.",
      "Los cortes por percentiles hacen que verde signifique el mejor cuarto de la ventana de calibración, que es un período de dolarización alta, y no un nivel deseable en abstracto. Cuando un componente se mueve cerca del extremo de su ventana, su posición se satura y el indicador deja de distinguir entre meses: la tabla de anclas y la serie muestran dónde está cayendo.",
      "El denominador del componente A incluye depósitos en dólares valuados en pesos, así que una devaluación baja el ratio aunque nadie cambie de cartera. El efecto es visible en diciembre de 2023 y en julio de 2025. La tensión cambiaria que eso refleja ya puntúa además por su cuenta en el sector externo, a través del tipo de cambio real.",
      "El componente A tiene estacionalidad de aguinaldo: junio promedia 1,7 puntos porcentuales por encima de la media y diciembre 1,2. Es chico frente al rango del indicador y no se corrige.",
      "La ficha original nombra el componente B como formación de activos externos del sector privado no financiero. El BCRA ya no publica ese rubro con ese nombre —reserva esa etiqueta para el sector financiero y el público— y lo del privado no financiero sale bajo el concepto 03, que es el que se usa.",
      "El componente B no distingue los dólares que quedan depositados en el sistema local de los que van al colchón. La ficha original describía esa distinción, pero ninguna serie publicada del balance cambiario la hace.",
    ],
    faltantes: "Un mes entra sólo si tiene los cinco insumos. Si falta cualquiera, ese punto no se calcula: nunca se imputa cero. La tarjeta conserva el último valor válido, señalado como desactualizado; sin dato utilizable, el índice macroeconómico renormaliza los componentes disponibles.",
    revisiones: "Las revisiones de la planilla del mercado de cambios se incorporan en la siguiente actualización. Los cortes por percentiles quedan congelados: no se recalculan con cada corrida, porque si se movieran con el último dato el puntaje de un mes dejaría de ser reproducible y la serie cambiaría hacia atrás sin que nadie tocara nada.",
    cambios: [
      { fecha: "2026-08-11", cambio: "El peso dentro de estabilidad monetaria pasa de 10% a 20%, para que su peso nominal en el índice quede a la altura del de las reservas, como pedía la ficha original. Ceden las expectativas y la brecha de crecimiento real entre agregados monetarios; la inflación realizada conserva su 40%." },
      { fecha: "2026-08-11", cambio: "Alta del indicador, a partir de la ficha Desequilibrio Monetario. Reemplaza a la presión de dolarización de carteras dentro de estabilidad monetaria. Los cortes de banda preliminares de la ficha se sustituyeron por percentiles reales de cada serie, como la propia ficha preveía: con los preliminares ninguno de los quince meses de la ventana daba verde, y su referencia de que más de 3.000 millones era comparable a julio de 2025 erraba por unos 80%, porque ese mes fueron 5.436 millones." },
      { fecha: "2026-08-25", cambio: "El componente B pasa a llamarse presión compradora de divisas. Se llamaba «fuga fuera del sistema» y no identifica eso: mide la compra neta de billetes y divisas del sector privado no financiero, y el BCRA estimó que cerca del 80% de esas compras quedó depositado localmente. Comprar divisas y sacarlas del sistema financiero son dos actos distintos. Las cuatro celdas de la matriz pasan a describir la combinación observada en vez del destino del dinero. El valor, la matriz y las bandas no cambian. Queda anotado que la asimetría de la matriz —degradar B cuesta 77,5 puntos y degradar A sólo 40— se justificaba con la tesis de la fuga y merece revisarse en la próxima recalibración." },
      { fecha: "2026-08-25", cambio: "Se salda la deuda anterior y aparece un defecto más grande que la escondía. (1) El componente A se calibraba contra 2021-2026, y 51 de esos 68 meses son de cepo: bajo cepo un ratio alto de pesos transaccionales no mide confianza, mide que no había dónde ir — el mismo argumento que la ficha ya había aceptado para B y no había aplicado a A. Las dos distribuciones casi no se tocan (el máximo del régimen abierto cae por debajo de la mediana del cepo), así que A quedaba clavada contra su piso y el indicador era casi unidimensional. Pasa a calibrarse en la misma ventana que B, desde la apertura del cepo. (2) Las dos esquinas cruzadas de la matriz pasan a valer lo mismo (58,75 cada una, contra 40 y 77,5): la asimetría había perdido su fundamento y el dato no pudo reponerlo. Se reparte en partes iguales la misma severidad total que la ficha les había dado a las dos juntas, así que cambia el orden y no el nivel y la forma de la matriz queda intacta. (3) Los cuadrantes dejan de nombrarse por colores, porque dos de ellos ahora puntúan igual. Junio de 2026 pasa de 50,86 a 38,69 puntos de tensión: +9,70 lo aporta la matriz y −13,67 la ventana." },
    ],
  },

  iai: {
    tipo: "indicador",
    id: "iai",
    cinturon: "macro",
    rezago: "El titular se calcula al último mes común de la construcción (ISAC) y los bienes de capital importados (unos 2 meses y medio); el componente más fresco se muestra como provisorio sin puntuar.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC: construcción y bienes de capital) + Dirección Nacional de los Registros Nacionales de la Propiedad del Automotor y de Créditos Prendarios (DNRPA: patentamientos comerciales, en acumulación)",
      operacion: "ISAC nivel general (serie original) + importaciones de bienes de capital del Intercambio Comercial Argentino + inscripciones iniciales de vehículos comerciales",
      serie: "ISAC: planilla original vigente, Cuadro 1; BK: planilla impo_uso_economico_<años>.xls, completada hacia atrás con 74.3_IIBCA_0_M_32 · dataset de inscripciones iniciales de la DNRPA (datos.jus.gob.ar)",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-3-42",
      acceso: "Automático: descubre las planillas originales vigentes del ISAC y del ICA; para BK, el original reemplaza íntegramente su ventana y la API conserva sólo la historia anterior; los patentamientos comerciales se acumulan mes a mes desde el portal de datos de justicia (la fuente solo publica el mes corriente).",
    },
    transformaciones: [
      "Variación interanual de cada componente al mes común, con niveles de precisión completa. La columna Bienes de capital (BK) excluye piezas y accesorios (PyA); se leen meses individuales, no acumulados del año.",
      "Promedio ponderado de construcción y bienes de capital (65% y 35%). Cuando los patentamientos comerciales acumulen trece meses hasta el mes de referencia y exista la comparación con ese mismo mes del año anterior, entran con 15%; construcción pasa a 55% y bienes de capital a 30%. Tarjeta e historia usan esta misma regla para cada mes. Si falta el dato de patentamientos del mes común, se conserva 65/35; no se sustituye por un mes distinto.",
    ],
    anclas: {
      bandas: [
        { banda: "> 37,97", puntaje: 100 },
        { banda: "19,07 – 37,97", puntaje: 80 },
        { banda: "−18,73 – 19,07", puntaje: 60 },
        { banda: "−37,63 – −18,73", puntaje: 35 },
        { banda: "≤ −37,63", puntaje: 10 },
      ],
      puntos: [[-37.63, 10], [-28.18, 35], [0.17, 60], [28.52, 80], [37.97, 100]],
      unidadCorta: "% interanual",
    },
    dobleUso: "Los bienes de capital son una subserie del ICA que alimenta el saldo comercial.",
    limitaciones: [
      "No mide depreciación ni inversión neta de reposición. Una variación interanual negativa de sus componentes no demuestra una disminución del stock de capital.",
      "Los bienes de capital se miden en dólares corrientes e incluyen el efecto de los precios internacionales: el índice de cantidades oficial es solo trimestral.",
      "El tercer componente (patentamientos comerciales) no tiene serie histórica pública: se acumula desde mediados de 2026 y recién tendrá comparación interanual a mediados de 2027.",
      "Los cortes son uno y dos desvíos robustos (rango intercuartil dividido 1,349) de la variación interanual de enero de 2004 a noviembre de 2023, antes del mandato, y quedan congelados. Se usa el desvío robusto y no el clásico porque los rebotes de más de 100 % de algunos años inflan el clásico.",
      "La historia que fija los cortes es un empalme: el ISAC con base 2004 hasta 2012 y el vigente desde 2013. En los meses en que las dos series se superponen difieren unos 3 puntos en promedio, así que los cortes son aproximados en esa medida.",
      "El piso de crecimiento de la población es fijo (0,17% anual, proyección del INDEC para 2025-2026): no se actualiza solo. La proyección vigente, basada en el Censo 2022, espera un crecimiento promedio de 0,16% por año hasta 2040, así que el corrimiento es chico y casi no cambia la lectura.",
    ],
    faltantes: "Sin patentamientos, la composición renormaliza a 65/35 (lo que ocurre mientras no haya patentamientos); sin mes común de las otras dos fuentes, se mantiene el último valor disponible señalado como desactualizado y la dimensión se renormaliza.",
    revisiones: "Tarjeta e historia se recalculan con los datos revisados de las fuentes y la composición correspondiente a cada mes; no son una reconstrucción de la información conocida originalmente en cada fecha.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La escala deja las bandas de ±2 y ±10 % puestas sobre 2024-2026, con las que 23 de 33 meses del mandato tocaban un extremo, y corta en uno y dos desvíos robustos (18,9 y 37,8 puntos) de la variación interanual de 2004-2023, centrados en el crecimiento de la población. Con agosto de 2026 (−1,74 %) el puntaje pasa de 52,0 a 58,3.", adr: "0404" },
      { fecha: "2026-09-08", cambio: "La planilla original de bienes de capital completa julio y reemplaza revisiones, conservando la API para años anteriores. Tarjeta e historia avanzan al mismo mes común con ISAC; la inversión física de julio da −5,66%.", adr: "0300" },
      { fecha: "2026-09-08", cambio: "El índice de producción industrial y el indicador sintético de la actividad de la construcción se leen de las planillas originales vigentes; tarjeta e historia absorben julio y las revisiones anteriores sin depender del atraso de la API.", adr: "0299" },
      { fecha: "2026-06-30", cambio: "Nace y entra al índice como parte de la sexta dimensión (inversión, 12%), sin el componente de patentamientos por falta de historia." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-04", cambio: "El titular pasa al último mes común de las fuentes (antes podía mezclar meses distintos bajo una sola etiqueta); el componente fresco queda como provisorio." },
      { fecha: "2026-09-08", cambio: "Tarjeta e historial comparten la regla de incorporación de patentamientos y exigen el mismo mes de referencia. Se evita una divergencia futura de fórmula; los tres meses actualmente acumulados no activan todavía ese componente.", adr: "0293" },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Inversión física (IAI)» a «Inversión física». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-09-30", cambio: "La escala se corre al crecimiento de la población (+0,17% anual según la proyección del INDEC con base en el Censo 2022). El verde ya no arranca en 0% sino en +0,17%: crecer menos que la población es invertir menos por habitante. Todas las anclas se corren lo mismo; el −5,66% de julio pasa de 36,4 a 35,7 puntos y sigue en naranja.", adr: "0341" },
      { fecha: "2026-10-16", cambio: "La dimensión propia de inversión (12% del índice macroeconómico) se fusiona con la de actividad: nace «Actividad e inversión», con 23%, y la inversión física pesa 30% de ella. Su peso en el índice baja de 12% a 6,9%: un solo indicador muy volátil ya no decide por sí solo más que toda la actividad junta." },
    ],
  },

  credito_privado: {
    tipo: "indicador",
    id: "credito_privado",
    cinturon: "macro",
    rezago: "El stock del Banco Central de la República Argentina (BCRA) es diario, pero el titular espera el índice de precios al consumidor (IPC) que lo deflacta: el dato fresco se muestra como provisorio sin puntuar.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA: stock de préstamos) + Instituto Nacional de Estadística y Censos (INDEC: índice de precios al consumidor como deflactor)",
      operacion: "Préstamos al sector privado (saldos a fin de mes), variación interanual real",
      serie: "API de Estadísticas Monetarias del BCRA (variable 117, préstamos al sector privado en pesos) + IPC 148.3_INIVELNAL_DICI_M_26",
      url: "https://www.bcra.gob.ar/PublicacionesEstadisticas/Principales_variables.asp",
      acceso: "Automático: API pública del BCRA y API de series de datos.gob.ar.",
    },
    transformaciones: [
      "Variación interanual del stock a fin de mes, deflactada por el IPC del mismo período: el crédito que efectivamente llegó, no el que infló la nominalidad.",
      "Mide crédito realizado — complementario de la capacidad prestable, que mide la capacidad de prestar.",
    ],
    anclas: {
      bandas: [
        { banda: "> 28,9", puntaje: 100 },
        { banda: "14,5 – 28,9", puntaje: 85 },
        { banda: "0 – 14,5", puntaje: 65 },
        { banda: "−14,5 – 0", puntaje: 45 },
        { banda: "−28,9 – −14,5", puntaje: 25 },
        { banda: "≤ −28,9", puntaje: 10 },
      ],
      puntos: [[-28.9, 10], [-21.7, 25], [-7.25, 45], [7.25, 65], [21.7, 85], [28.9, 100]],
      unidadCorta: "% interanual real",
    },
    dobleUso: "La misma serie se sigue extrayendo como contexto no publicado. El cinturón de impacto social usó las líneas a familias (tarjetas y personales) para un componente de endeudamiento que dejó de integrar el índice de impacto social en julio de 2026: leía el crecimiento de la deuda real como mayor acceso al crédito. Esa dimensión la mide la mora desde entonces.",
    limitaciones: [
      "La escala se centra en 0 (el crédito real ni crece ni cae) y corta en uno y dos desvíos de la variación real de enero de 2004 a noviembre de 2023, antes del mandato; los cortes quedan congelados. Para esa historia la inflación se empalma con los índices de precios del Gran Buenos Aires hasta 2006, de San Luis de 2007 a 2012 y de la Ciudad de Buenos Aires de 2012 a 2016, porque el índice nacional de esos años no es confiable.",
      "El mandato está fuera de todo el rango previo: entre 2004 y 2023 el crédito real nunca cayó más de 35,7 % ni creció más de 27,2 % interanual, y en 2024-2025 cayó más que eso y después creció más de cuatro veces ese máximo. Por eso el indicador sigue tocando los extremos de la escala con frecuencia: es un dato del período, no un defecto de los cortes, que no se estiran para absorberlo.",
      "Agregado total: no distingue empresas de familias ni líneas de crédito.",
    ],
    faltantes: "Sin mes común entre stock e IPC, se mantiene el último valor disponible, señalado como desactualizado; sin dato, capacidad prestable y costo del Tesoro renormalizan dentro de la dimensión de financiamiento.",
    revisiones: "Los saldos del BCRA no se revisan de forma habitual; la serie se regenera completa (desde diciembre de 2023) en cada actualización.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La escala deja las bandas calibradas sobre la remonetización 2024-2026 y pasa a centrarse en 0, con cortes en uno y dos desvíos (14,5 y 28,9 puntos) de la variación real de 2004-2023. Con septiembre de 2026 (−1,2 %) el puntaje pasa de 33,4 a 53,3.", adr: "0404" },
      { fecha: "2026-10-27", cambio: "Las reservas netas salen de «Capacidad y costo del financiamiento» y pasan al «Sector externo». El peso de este indicador en el índice macroeconómico no cambia (3,2 %).", adr: "0387" },
      { fecha: "2026-07-03", cambio: "Nace y entra al índice: rescata la única señal no redundante de los cuatro contextos nominales (que dejan de publicarse); la dimensión de financiamiento queda 45% reservas + 40% capacidad prestable + 15% crédito." },
      { fecha: "2026-07-04", cambio: "El titular pasa al último mes con IPC cerrado; el dato diario fresco queda como provisorio (antes se deflactaba el préstamo del día con un IPC de dos meses atrás)." },
      { fecha: "2026-08-25", cambio: "El titular pasa a medir sólo el crédito EN PESOS (BCRA var. 117). Usaba la var. 26, que el propio catálogo del BCRA declara `MEyML`: pesos más la cartera en dólares valuada en pesos. Con esa serie una devaluación revaluaba la cartera sin que se prestara un peso más y entraba como crecimiento real: en julio de 2026 publicaba +2,5% mientras el crédito en pesos caía 1,5%. La cartera en moneda extranjera no se descarta —se publica en el desglose, en dólares y en pesos, junto con el total— pero deja de decidir el titular. La serie se rehace entera: las dos variables no son empalmables porque no comparten universo.", adr: "0251" },
    ],
  },

  resultado_primario: {
    tipo: "indicador",
    id: "resultado_primario",
    cinturon: "macro",
    rezago: "Unas dos semanas y media: Economía publica el mes entre el 16 y el 18 del mes siguiente.",
    fuente: {
      organismo: "Secretaría de Hacienda (resultado primario) + recaudación nacional",
      operacion: "Informe mensual de ingresos y gastos del Sector Público Nacional, y recaudación tributaria total",
      serie: "Resultado primario mensual y recaudación total mensual, ambos en millones de pesos",
      url: "https://www.argentina.gob.ar/economia/sechacienda/infoestadistica",
      acceso: "Automático: planillas mensuales de Economía (ingresos y gastos, y recaudación) para el último mes y API de series de tiempo del Estado nacional para la historia.",
    },
    transformaciones: [
      "Ambas series se acumulan en ventanas de doce meses. El resultado primario mensual es fuertemente estacional —diciembre da déficit todos los años por el aguinaldo y el cierre del ejercicio, enero da superávit alto—, así que puntuar el mes suelto marcaría un colapso fiscal cada diciembre.",
      "El resultado primario acumulado se divide por la recaudación tributaria acumulada del mismo período. La recaudación se usa como escala: no representa todos los ingresos del mismo universo contable del resultado primario.",
      "Se normaliza contra la recaudación y no contra el producto ni contra los precios: no hay producto nominal mensual publicado, y usar el índice de precios sumaría una dependencia más a un deflactor que ya interviene en otros tres indicadores del índice.",
      "El puntaje se interpola entre cinco anclas: el equilibrio fiscal vale 50, y a cada lado hay uno y dos desvíos de la misma serie entre enero de 2004 y noviembre de 2023, antes del mandato (−23,8 → 10 · −11,9 → 30 · 0 → 50 · 11,9 → 80 · 23,8 → 100). El primer desvío de superávit suma más puntos que lo que resta el primero de déficit, porque un déficit sostenido ya es tensión. Las anclas quedan congeladas.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −11,9", puntaje: 10 },
        { banda: "−11,9 – 0", puntaje: 30 },
        { banda: "0 – 11,9", puntaje: 50 },
        { banda: "11,9 – 23,8", puntaje: 80 },
        { banda: "> 23,8", puntaje: 100 },
      ],
      puntos: [[-23.8, 10], [-11.9, 30], [0, 50], [11.9, 80], [23.8, 100]],
      unidadCorta: "% de la recaudación",
    },
    limitaciones: [
      "El denominador es la recaudación tributaria, no el total de ingresos del Sector Público Nacional: sirve como escala estable y comparable en el tiempo, pero no es un cociente entre magnitudes del mismo universo contable.",
      "Es resultado primario: excluye los intereses de la deuda. Un superávit primario alto convive con déficit financiero si la carga de intereses es grande.",
      "La ventana de doce meses suaviza la estacionalidad pero también demora en reflejar un cambio de régimen fiscal: un giro brusco tarda meses en verse completo.",
      "No mide la calidad del ajuste: el mismo resultado puede alcanzarse recortando gasto de capital o licuando jubilaciones, y el indicador no los distingue.",
      "Antes de 2015 el resultado primario incluye las rentas que el Banco Central y el Fondo de Garantía de Sustentabilidad transferían al Tesoro, que inflan los superávits de 2007 a 2014; la serie oficial mensual sin esas rentas no está publicada, así que la historia que fija las anclas no se puede limpiar. Por eso las anclas son desvíos y no percentiles: sin esos años el desvío cambia poco y el puntaje se mueve alrededor de un punto, mientras que los percentiles se corrían más de diez.",
    ],
    faltantes: "Sin una ventana completa de doce meses se conserva el último valor disponible, señalado como desactualizado; la recaudación queda como único indicador de la dimensión de cuentas fiscales.",
    revisiones: "Las cifras fiscales pueden revisarse en publicaciones posteriores; la serie se regenera completa desde diciembre de 2023 en cada actualización.",
    cambios: [
      { fecha: "2027-01-02", cambio: "La recaudación del último mes sale del cuadro que Economía publica el primer día hábil del mes siguiente; la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. En los meses que tienen las dos fuentes los números coinciden. El resultado primario de noviembre de 2026 ya estaba y esperaba ese denominador.", adr: "0461" },
      { fecha: "2026-11-27", cambio: "El último mes sale de la planilla del informe mensual de ingresos y gastos que Economía publica el día del comunicado fiscal (16 a 18 del mes siguiente); la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. Con eso octubre de 2026 entra el 27-nov en vez de esperar a la API. En los meses que tienen las dos fuentes los números son idénticos.", adr: "0443" },
      { fecha: "2026-10-28", cambio: "La escala de −5 a +8 %, puesta mirando diciembre de 2023 y el programa estabilizado, se reemplaza por anclas de la historia 2004-2023: el equilibrio vale 50 y a cada lado hay uno y dos desvíos (11,9 puntos). Con agosto de 2026 (6,02 %) el puntaje pasa de 85,1 a 65,2: un superávit de ese tamaño se lee bien, no como óptimo.", adr: "0403" },
      { fecha: "2026-10-27", cambio: "La dimensión «Viabilidad fiscal-comercial» pasa a llamarse «Cuentas fiscales» y se queda con este indicador y la recaudación: el saldo comercial se fue al «Sector externo». Su peso en el índice macroeconómico no cambia (12 %).", adr: "0387" },
      { fecha: "2026-07-18", cambio: "Nace y entra como componente principal de la dimensión fiscal-comercial (50%), que hasta entonces medía la viabilidad fiscal por los ingresos: la recaudación baja al 30% y el saldo comercial al 20%." },
    ],
  },

  costo_financiamiento_tesoro: {
    tipo: "indicador",
    id: "costo_financiamiento_tesoro",
    cinturon: "macro",
    rezago: "La planilla anual se completa con gacetillas de meses cerrados cuya cobertura fue revisada. Un mes sin cierre documentado espera a la planilla; no se publica una muestra de licitaciones como mes completo.",
    fuente: {
      organismo: "Secretaría de Finanzas (colocaciones de deuda) + Banco Central de la República Argentina (BCRA: expectativas de inflación)",
      operacion: "Colocaciones de letras y bonos del Tesoro en el mercado local, y expectativa de inflación a doce meses",
      serie: "Planillas anuales de colocaciones (hojas de letras y bonos) + relevamiento de expectativas de mercado",
      url: "https://www.argentina.gob.ar/economia/finanzas/deudapublica/colocacionesdedeuda",
      acceso: "Automático: planilla anual, gacetillas incluidas en el registro de meses completos y expectativas BCRA. Incorporar otro mes al registro requiere revisar su cobertura.",
    },
    transformaciones: [
      "De cada colocación se obtiene la tasa efectiva anual implícita a partir del precio de corte, la fecha de vencimiento y la forma de pago del instrumento.",
      "Para meses cerrados posteriores a la planilla se usa la tasa interna de retorno efectiva anual (TIREA) publicada en las gacetillas oficiales. La liquidación se verifica en el llamado. Cuando la planilla incorpora el mes, tiene prioridad y puede revisar sus cifras: no se suman ambas fuentes.",
      "Las colocaciones del mes se promedian ponderando por el monto adjudicado: una licitación chica no mueve el promedio como una grande.",
      "Solo entran los instrumentos a tasa fija en pesos. Los ajustados por inflación, los atados al dólar y los de tasa variable quedan afuera porque su rendimiento no es comparable con el de una tasa fija.",
      "Al promedio se le descuenta la inflación esperada a doce meses, para leer la tasa en términos reales.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −5", puntaje: 20 },
        { banda: "−5 – 0", puntaje: 55 },
        { banda: "0 – 6", puntaje: 100 },
        { banda: "6 – 12", puntaje: 75 },
        { banda: "12 – 20", puntaje: 45 },
        { banda: "> 20", puntaje: 15 },
      ],
      puntos: [[-5, 20], [-2.5, 55], [3, 100], [9, 75], [16, 45], [20, 15]],
      unidadCorta: "% real",
    },
    limitaciones: [
      "Es el único indicador del tablero cuya escala premia el punto medio y castiga los dos extremos: una tasa real muy negativa significa que el Estado se financia licuando al ahorrista, y una muy alta que la deuda crece más rápido que la economía.",
      "La escala satura por arriba: toda tasa real mayor a 20 % puntúa lo mismo, así que no distingue un 21 % de un 34 %. Importa porque la serie la superó: en agosto de 2025 llegó a 33,8 % y en septiembre de 2025 a 30,3 %, los dos con el mismo puntaje que un mes apenas por encima de 20 %. Que el peor tramo sature es deliberado —como la inflación por encima de 3,5 % mensual—; el corte es conceptual y no se movió para distinguir ese episodio (declarado en octubre de 2026, a pedido de la revisión macro de Luis Babino).",
      "Se expresa en tasa efectiva anual, no en tasa nominal anual. A tasas altas la diferencia es enorme: la letra colocada en diciembre de 2023 equivalía a 105% nominal y a 169% efectiva.",
      "Los meses sin colocaciones a tasa fija en pesos no tienen dato: enero y febrero de 2024 quedan fuera de la serie porque todo lo emitido en esos meses se ajustaba por inflación.",
      "El promedio mezcla plazos: un mes con colocaciones largas y otro con cortas no son estrictamente comparables cuando la curva de tasas tiene pendiente.",
      "El deflactor es una expectativa relevada por encuesta, la misma que usa el indicador de expectativas de inflación.",
    ],
    faltantes: "Sin colocaciones a tasa fija en el mes se conserva el último valor disponible, señalado como desactualizado; capacidad prestable y crédito renormalizan dentro de la dimensión de financiamiento.",
    revisiones: "Las planillas del año en curso se actualizan a lo largo del año; la serie se regenera completa desde diciembre de 2023 en cada actualización.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La ficha declara que la escala satura por encima de 20 % real y que la serie la superó en agosto y septiembre de 2025. No cambia el cálculo." },
      { fecha: "2026-10-27", cambio: "Las reservas netas salen de «Capacidad y costo del financiamiento» y pasan al «Sector externo». El peso de este indicador en el índice macroeconómico no cambia (4 %).", adr: "0387" },
      { fecha: "2026-07-18", cambio: "Nace y entra al índice con el 25% de la dimensión de financiamiento, que pasa a llamarse capacidad y costo del financiamiento; los otros tres componentes se recortan en proporción. Cubre el precio del financiamiento del Estado, que la dimensión no medía." },
      { fecha: "2026-08-25", cambio: "La TIREA deja de reconstruirse desde precio y fechas y se lee del cupón, que es donde la Secretaría la publica —(1 + tasa efectiva mensual)^12 − 1—. La reconstrucción anterior capitalizaba por meses de calendario enteros en vez del plazo real: en la letra capitalizable del Tesoro (LECAP) S13N6 publicaba 32,17% donde la fuente informó 28,32%, y el indicador daba 8,07% real en lugar de 4,92%. Toda la serie desde diciembre de 2023 se recalculó; el desvío iba de −17,8 a +22,0 puntos según el mes, así que un valor anterior a esta fecha no se compara con uno posterior.", adr: "0238" },
      { fecha: "2026-08-25", cambio: "La tasa de cada colocación pasa a ser la TIREA de corte —el rendimiento que fija el precio al que se colocó— y no la tasa contractual del instrumento. Leer el cupón sólo es correcto en una emisión nueva a la par; en una reapertura el cupón fija el flujo y el precio fija el rendimiento. En la reapertura de la LECAP S30N6 del 15 de julio de 2026, colocada a $1.194, el indicador informaba 31,37% donde la Secretaría publicó 25,59%, y julio salía 5,80% real en vez de 4,13%. La convención de días se calibró contra catorce tasas de corte publicadas entre julio de 2025 y agosto de 2026. Toda la serie desde diciembre de 2023 se recalculó: cambian 22 de los 40 meses con colocaciones, así que un valor anterior a esta fecha no se compara con uno posterior.", adr: "0258" },
      { fecha: "2026-09-08", cambio: "Agosto se completa con cuatro colocaciones de las gacetillas oficiales. Un complemento incompleto falla entero; se separa la caché por ventana histórica para que la consulta corta no recorte el backfill.", adr: "0288" },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // Política — puntúa en el ITCP (paramétrica de 5 dimensiones ponderadas,
  // jul-2026); la tensión del cinturón es (100 − ITCP) / 10
  // ═══════════════════════════════════════════════════════════════════════
  votometro_ventaja_lla: {
    tipo: "indicador",
    id: "votometro_ventaja_lla",
    cinturon: "politica",
    rezago: "El Votómetro se actualiza cuando las consultoras publican encuestas nuevas (cadencia irregular, típicamente semanas); el informe recalcula la ventaja todos los días con lo cargado.",
    fuente: {
      organismo: "Fundación CIGOB — Votómetro",
      operacion: "Agregador de encuestas de intención de voto: sondeos incluidos en la curaduría desde diciembre de 2023, con calificación de calidad por consultora; no acredita exhaustividad de todos los estudios publicados",
      url: "https://cigob-landing.vercel.app/votometro/",
      acceso: "Automático: lee el listado de encuestas que publica el Votómetro; si el sitio no responde, usa la última copia local.",
    },
    transformaciones: [
      "Solo cuentan las encuestas de los últimos 60 días desde el sondeo más reciente.",
      "Cada encuesta pondera por recencia (el peso decae con los días) y por la calificación de calidad de la consultora (A pesa 3, B pesa 2, C pesa 1).",
      "El indicador es la diferencia entre La Libertad Avanza y el Partido Justicialista en esas intenciones ponderadas, en puntos porcentuales.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas de la ventaja, interpolado entre anclas (traduce el semáforo de Luis) — los cortes de banda del motor son 14, 8, 2 y −2 puntos porcentuales, elegidos para que los cruces de COLOR caigan en los umbrales que pidió Luis: más de +8 puntos → verde, el más alto; entre +8 y +5 → amarillo; entre +5 y 0 → naranja; 0 o menos → rojo, el más bajo.",
      "Es el único indicador de la dimensión de imagen y voto del índice del cinturón — la dimensión que pesa deliberadamente menos que las otras seis, porque el proyecto distingue capital político de popularidad electoral.",
    ],
    dobleUso: "El mismo dato alimentó el indicador de clima electoral del antiguo cinturón espíritu de época. Ese cinturón salió del monitor el 14 de agosto de 2026, eliminando el segundo aporte de este indicador al índice global.",
    limitaciones: [
      "La fuente es una curaduría propia de encuestas de terceros, no un registro oficial.",
      "Sin encuestas nuevas ni revisiones, el valor permanece constante: todos los pesos exponenciales reciben el mismo factor diario, que se cancela al normalizar. La ventana de 60 días está anclada en el último sondeo, no en el día de consulta.",
      "El monitor usa recencia y calidad sobre sondeos de espacios políticos. No reproduce el modelo completo de cinco factores, candidatos y simulaciones del Votómetro; su ventaja no equivale a una probabilidad electoral ni sirve como validación externa independiente del propio CIGOB.",
      "Si pasan más de 60 días sin sondeos, el indicador se marca como desactualizado.",
    ],
    faltantes: "Si la lectura falla, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "La serie mensual completa se rederiva de las encuestas en cada actualización: un sondeo cargado con retraso corrige los meses que toca. No es un archivo de lo conocido en cada fecha. La serie evalúa el mismo esquema al cierre de cada mes; consultar otro día no cambia por sí solo el promedio. Titular e historia pueden diferir en una décima por el orden de redondeo de La Libertad Avanza y el Partido Justicialista.",
    cambios: [
      { fecha: "2026-05", cambio: "Incorporado al cinturón político como medida del capital electoral del oficialismo." },
      { fecha: "2026-06-30", cambio: "Serie mensual reconstruida hacia atrás hasta diciembre de 2023, evaluando la misma ponderación al cierre de cada mes." },
      { fecha: "2026-07-07", cambio: "Pasa a puntuar dentro del índice político (índice paramétrico de cinco dimensiones ponderadas), como único indicador de la dimensión de imagen y voto — antes el cinturón promediaba en partes iguales las tensiones de sus indicadores." },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Ventaja LLA−PJ (Votómetro)» a «Ventaja LLA−PJ». Se saca «Votómetro» por nombrar el método, no el dato; LLA y PJ se conservan porque son las siglas públicas de las fuerzas.", adr: "0311" },
      { fecha: "2026-09-15", cambio: "Corrige la decisión anterior: anclas recalibradas para traducir el semáforo verde/amarillo/naranja/rojo que pidió Luis, en vez de los márgenes simétricos ±5/±15 puntos porcentuales anteriores. El indicador conserva el rango 0-100 (una quinta banda arriba de +8 puntos porcentuales evita bajar el techo a 60, como hacía la primera versión de este ADR).", adr: "0312,0121" },
      { fecha: "2026-10-07", cambio: "Sale del Monitor. El Votómetro pasa a ser un producto aparte de CiGob y deja de puntuar en el índice político, donde era el único indicador de la dimensión de imagen y voto (7%). Su último dato publicado fue una ventaja de 4,3 puntos, de la edición del 22 de julio de 2026. Esta ficha queda como registro de cómo se construyó el indicador mientras estuvo.", adr: "0344" },
      { fecha: "2026-09-22", cambio: "Las encuestas se leen de la edición vigente del Votómetro en la web de CiGob, donde se publica por ediciones mensuales desde el 16 de septiembre de 2026. El sitio anterior queda como respaldo." },
    ],
  },

  insistencias_vetos: {
    tipo: "indicador",
    id: "insistencias_vetos",
    cinturon: "politica",
    rezago: "Las actas de votación se publican con algunos días de demora respecto de la sesión; InfoLeg carga las leyes y los decretos al ritmo del Boletín Oficial.",
    fuente: {
      organismo: "Cámara de Diputados · Senado de la Nación · InfoLeg",
      operacion: "Actas de votación nominal de ambas cámaras y base de legislación nacional — vetos presidenciales insistidos por las dos cámaras",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Semiautomático: registro versionado de vetos y decretos verificado a mano contra InfoLeg y las actas, que la corrida actualiza en cada actualización; es el mismo registro que usaban los desafíos legislativos.",
    },
    transformaciones: [
      "Un veto cuenta cuando las dos cámaras insistieron con dos tercios y la ley quedó promulgada por insistencia (artículo 83 de la Constitución). Se fecha en la insistencia de la segunda cámara. La corrida detecta la insistencia consumada cuando la ley aparece publicada, unas semanas después del voto; si todavía no tiene registrado el voto de alguna de las dos cámaras, la fecha provisoria es la de publicación. Una insistencia que no alcanza los dos tercios, o que vota una sola cámara, no cuenta.",
      "Se suman los de los últimos doce meses calendario, hasta el día de la actualización.",
    ],
    anclas: {
      bandas: [
        { banda: "0", puntaje: 100 },
        { banda: "1 (punto medio de 0 – 2)", puntaje: 60 },
        { banda: "3 (punto medio de 2 – 4)", puntaje: 35 },
        { banda: "4 o más", puntaje: 10 },
      ],
      puntos: [[0, 100], [1, 60], [3, 35], [4, 10]],
      unidadCorta: "vetos (12 meses)",
    },
    incidenciaTexto: [
      "Integra la dimensión de poder legislativo del índice político, junto a la eficacia legislativa, la cobertura de cargos de juez y el otro conteo de derrotas consumadas. Menos es mejor.",
      "Las anclas son conceptuales: el cero tiene significado propio —el Congreso no le dio vuelta ninguna norma al Ejecutivo— y cada evento es excepcional, así que uno ya es amarillo, tres naranja y cuatro o más rojo. Los valores de la tabla son anclas, no tramos: entre una y otra el puntaje se interpola en línea recta (con 2 da 47,5) y con 4 o más queda en 10. Un cero no es ausencia de dato: es la lectura más favorable.",
    ],
    limitaciones: [
      "Una insistencia aprobada por una sola cámara (el caso del fondo de aportes del Tesoro a provincias, septiembre de 2025) no cuenta, aunque sea una señal política: queda a la vista en el registro.",
      "Cuenta eventos, no su importancia: una norma central y una menor pesan igual.",
      "La ventana contiene pocos eventos, así que uno solo que entra o sale mueve el indicador de manera perceptible.",
    ],
    faltantes: "Si el registro de eventos no se pudo actualizar, el conteo sale del último registro verificado y la tarjeta lo marca como desactualizado: no se puede afirmar que no hubo eventos nuevos.",
    revisiones: "El registro se revisa en cada actualización: si una fuente carga un acta con retraso, el conteo se corrige solo hacia atrás.",
    cambios: [
      { fecha: "2026-11-15", cambio: "Con la escala de color nueva, dos casos en doce meses salían naranja, contra la regla escrita (uno o dos, amarillo; tres, naranja; cuatro o más, rojo). Se fija el puntaje de dos casos en el borde del amarillo; los demás no cambian.", adr: "0427" },
      { fecha: "2026-11-04", cambio: "Pasa de 15% a 12,5% de poder legislativo, que suma la cobertura de cargos de juez y deja la producción legislativa: casi nunca hay eventos y la tarjeta pasa casi todos los meses en 100, así que no conviene que pese más. Como la dimensión pasa de 22,58% a 38,71% del índice, en el índice político sube de 3,4% a 4,8%.", adr: "0422" },
      { fecha: "2026-10-28", cambio: "Se fecha siempre en el voto de la segunda cámara, también cuando la corrida detecta la insistencia por la publicación de la ley; antes, un caso nuevo habría quedado fechado en la publicación. Cotejado contra el Boletín Oficial: desde octubre de 2025 no hubo vetos nuevos ni leyes promulgadas por insistencia. No cambia ningún conteo publicado.", adr: "0410" },
      { fecha: "2026-10-27", cambio: "Entra al índice político en reemplazo de las sesiones caídas por falta de quórum y de las normas desafiadas en el recinto, que la revisión del 26 de octubre consideró mal formuladas. Cuenta sólo lo consumado en las dos cámaras. En todo el mandato hubo tres: discapacidad (4 de septiembre de 2025), financiamiento universitario y Garrahan (2 de octubre de 2025). Con los datos del 27 de octubre de 2026 la ventana da cero y el índice político no cambia.", adr: "0377" },
    ],
  },

  rechazos_decretos: {
    tipo: "indicador",
    id: "rechazos_decretos",
    cinturon: "politica",
    rezago: "Las actas de votación se publican con algunos días de demora respecto de la sesión; InfoLeg carga las leyes y los decretos al ritmo del Boletín Oficial.",
    fuente: {
      organismo: "Cámara de Diputados · Senado de la Nación · InfoLeg",
      operacion: "Actas de votación nominal de ambas cámaras y base de legislación nacional — decretos de necesidad y urgencia y delegados rechazados por las dos cámaras",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Semiautomático: registro versionado de vetos y decretos verificado a mano contra InfoLeg y las actas, que la corrida actualiza en cada actualización; es el mismo registro que usaban los desafíos legislativos.",
    },
    transformaciones: [
      "Un decreto de necesidad y urgencia o delegado cuenta cuando lo rechazaron las dos cámaras, que es lo que lo deroga según la ley 26.122 (artículo 24). Se fecha en el rechazo de la segunda cámara. El rechazo de una sola cámara deja el decreto en pie y no cuenta.",
      "Se suman los de los últimos doce meses calendario, hasta el día de la actualización.",
    ],
    anclas: {
      bandas: [
        { banda: "0", puntaje: 100 },
        { banda: "1 (punto medio de 0 – 2)", puntaje: 60 },
        { banda: "3 (punto medio de 2 – 4)", puntaje: 35 },
        { banda: "4 o más", puntaje: 10 },
      ],
      puntos: [[0, 100], [1, 60], [3, 35], [4, 10]],
      unidadCorta: "decretos (12 meses)",
    },
    incidenciaTexto: [
      "Integra la dimensión de poder legislativo del índice político, junto a la eficacia legislativa, la cobertura de cargos de juez y el otro conteo de derrotas consumadas. Menos es mejor.",
      "Las anclas son conceptuales: el cero tiene significado propio —el Congreso no le dio vuelta ninguna norma al Ejecutivo— y cada evento es excepcional, así que uno ya es amarillo, tres naranja y cuatro o más rojo. Los valores de la tabla son anclas, no tramos: entre una y otra el puntaje se interpola en línea recta (con 2 da 47,5) y con 4 o más queda en 10. Un cero no es ausencia de dato: es la lectura más favorable.",
    ],
    limitaciones: [
      "El rechazo de una sola cámara, como el del Senado al decreto 70/2023 en marzo de 2024, es una derrota política pero no deroga la norma, y no cuenta.",
      "Cuenta eventos, no su importancia: una norma central y una menor pesan igual.",
      "La ventana contiene pocos eventos, así que uno solo que entra o sale mueve el indicador de manera perceptible.",
    ],
    faltantes: "Si el registro de eventos no se pudo actualizar, el conteo sale del último registro verificado y la tarjeta lo marca como desactualizado: no se puede afirmar que no hubo eventos nuevos.",
    revisiones: "El registro se revisa en cada actualización: si una fuente carga un acta con retraso, el conteo se corrige solo hacia atrás.",
    cambios: [
      { fecha: "2026-11-15", cambio: "Con la escala de color nueva, dos casos en doce meses salían naranja, contra la regla escrita (uno o dos, amarillo; tres, naranja; cuatro o más, rojo). Se fija el puntaje de dos casos en el borde del amarillo; los demás no cambian.", adr: "0427" },
      { fecha: "2026-11-04", cambio: "Pasa de 15% a 12,5% de poder legislativo, que suma la cobertura de cargos de juez y deja la producción legislativa: casi nunca hay eventos y la tarjeta pasa casi todos los meses en 100, así que no conviene que pese más. Como la dimensión pasa de 22,58% a 38,71% del índice, en el índice político sube de 3,4% a 4,8%.", adr: "0422" },
      { fecha: "2026-10-28", cambio: "Cotejado contra las resoluciones de las dos cámaras publicadas en el Boletín Oficial: las últimas que rechazan decretos son las del 25 de agosto de 2025, así que la ventana de doce meses da cero de verdad. Los nombres de los decretos se escriben sin siglas. No cambia el conteo.", adr: "0410" },
      { fecha: "2026-10-27", cambio: "Entra al índice político en reemplazo de las sesiones caídas por falta de quórum y de las normas desafiadas en el recinto, que la revisión del 26 de octubre consideró mal formuladas. Cuenta sólo los decretos derogados por las dos cámaras. En todo el mandato hubo seis: los fondos reservados de inteligencia (12 de septiembre de 2024) y cinco el 21 de agosto de 2025 (marina mercante, Cultura, Datos Genéticos, Vialidad, y el de los institutos de tecnología agropecuaria e industrial). Con los datos del 27 de octubre de 2026 la ventana da cero y el índice político no cambia.", adr: "0377" },
    ],
  },

  desafios_legislativos: {
    tipo: "indicador",
    id: "desafios_legislativos",
    cinturon: "politica",
    rezago: "Las actas de votación se publican con algunos días de demora respecto de la sesión; InfoLeg carga los vetos al ritmo del Boletín Oficial.",
    fuente: {
      organismo: "Cámara de Diputados · Senado de la Nación · InfoLeg",
      operacion: "Actas de votación nominal de ambas cámaras y base de legislación nacional — normas del Poder Ejecutivo sometidas a votación en el recinto",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Semiautomático: clasifica las actas de votación de ambas cámaras y las cruza con los vetos de InfoLeg; los casos ambiguos del registro compartido con bloqueo sostenido quedan pendientes de revisión humana.",
    },
    transformaciones: [
      "Una norma cuenta como desafiada cuando el Congreso la somete a votación en el recinto: un veto presidencial sobre el que se vota una insistencia, o un decreto puesto a consideración bajo el procedimiento de la ley 26.122.",
      "Cada norma se cuenta una sola vez, en el mes de su primer desafío, aunque después vuelva al recinto.",
      "Se suman las de los últimos doce meses calendario. No importa el resultado: entran tanto las que el Gobierno terminó perdiendo como las que logró sostener.",
      "Cuando la ventana da cero, la tarjeta agrega —del registro histórico completo, no de un número fijo— qué proporción de las normas desafiadas en algún momento desde marzo de 2024 sigue en pie: es el dato que hasta el 16 de septiembre de 2026 publicaba el bloqueo sostenido.",
    ],
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice político: contaba toda norma del Ejecutivo llevada al recinto, ganara o perdiera. Lo reemplazan dos conteos de lo consumado en las dos cámaras: los vetos insistidos y los decretos derogados. Se sigue calculando y su serie se conserva.",
      "El puntaje del índice se asigna por bandas del conteo, interpolado entre anclas: 2 desafíos o menos en doce meses → el más alto; entre 2 y 5 → alto; entre 5 y 9 → moderado; entre 9 y 12 → bajo; más de 12 → el más bajo. Las anclas parten de que desafiar una norma del Ejecutivo en el recinto es un acto excepcional, que exige mayorías especiales o un procedimiento específico: un puñado al año ya es confrontación abierta.",
      "Hasta septiembre de 2026 integró la dimensión de poder legislativo del índice del cinturón, junto a la eficacia parlamentaria, la razón de decretos de necesidad y urgencia por ley, las sesiones caídas por quórum y la producción legislativa. Cuando faltaba universo en un componente, su peso se redistribuye entre los que puntúan; la tabla de incidencia muestra el peso efectivo del corte.",
      "Un cero en esta tarjeta no es ausencia de señal: es la lectura más favorable del par (nadie desafió ninguna norma), y desde el 16 de septiembre de 2026 la tarjeta lo dice así en vez de leerlo como «no pasó nada».",
    ],
    limitaciones: [
      "La ventana contiene pocos eventos —entre cuatro y trece en el período disponible—, así que un solo desafío que entra o sale mueve el indicador de manera perceptible.",
      "Cuenta el acto de desafiar, no su importancia: una norma central y una menor pesan igual.",
      "Comparte registro de eventos con el bloqueo sostenido, que dejó de publicarse como tarjeta el 16 de septiembre de 2026 por enmudecer justo cuando la ventana da cero desafíos — su tasa de supervivencia histórica es la que esta tarjeta cita cuando el conteo es cero.",
    ],
    faltantes: "Si el registro de eventos no está disponible, se mantiene el último valor, señalado como desactualizado. Un mes sin desafíos no es un dato faltante: es un cero, e indica que el Congreso no confrontó.",
    revisiones: "El registro se reconstruye completo en cada actualización: si una fuente carga un acta con retraso, el conteo se corrige solo hacia atrás.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Desde noviembre de 2026 el sitio de votaciones de la Cámara de Diputados bloquea las consultas. Cuando no entrega un acta, el acta se lee de ArgentinaDatos, un proyecto abierto que replica las mismas actas: son las mismas votaciones, con los mismos totales y encabezados que el documento de la Cámara. No cambia el cálculo.", adr: "0434" },
      { fecha: "2026-10-27", cambio: "Sale del índice político, junto con las sesiones caídas por falta de quórum: la revisión del 26 de octubre los consideró mal formulados. Contaba el intento y no la derrota. Lo reemplazan los vetos insistidos por las dos cámaras y los decretos derogados por las dos, que toman su 15%. Se sigue calculando. Con los datos del 27 de octubre de 2026 las dos tarjetas nuevas dan cero, como daba ésta, y el índice político no cambia.", adr: "0377" },
      { fecha: "2026-09-16", cambio: "La tarjeta agrega, cuando el conteo da cero, la tasa histórica de supervivencia de las normas desafiadas —el dato que publicaba el bloqueo sostenido, que sale del índice y del tablero por enmudecer justo en ese caso.", adr: "0330" },
      { fecha: "2026-09-08", cambio: "Cero desafíos es válido sólo con cobertura completa del universo compartido. Una consulta fallida no acredita ausencia de eventos.", adr: "0276" },
      { fecha: "2026-07-19", cambio: "Entra al índice en reemplazo de las derrotas legislativas, que medían casi exactamente lo mismo que el bloqueo sostenido: desde marzo de 2025 ambos indicadores arrojaban mes a mes el mismo número, y entre los dos se llevaban el 40% de la dimensión para responder una sola pregunta. Las derrotas se siguen relevando y quedan a la vista como dato dentro de la ficha del bloqueo." },
    ],
  },

  brecha_obra_publica: {
    tipo: "indicador",
    id: "brecha_obra_publica",
    cinturon: "politica",
    rezago: "El Instituto Nacional de Estadística y Censos (INDEC) publica la encuesta junto con el informe mensual de la construcción. Su fecha de publicación es distinta del horizonte trimestral de expectativas: la serie identifica el inicio de ese horizonte y no acredita disponibilidad pública en ese mes.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Encuesta Cualitativa de la Construcción — expectativas de las empresas sobre el nivel de actividad de los próximos tres meses, con respuestas separadas para obra pública y obra privada (Cuadro 7.1)",
      url: "https://www.indec.gob.ar/Nivel4/Tema/3/3/42",
      acceso: "Automático: descarga la planilla oficial del indicador sintético de la actividad de la construcción y lee el cuadro de expectativas.",
    },
    transformaciones: [
      "Para cada grupo de empresas se calcula un saldo de respuesta: el porcentaje que espera que su actividad aumente menos el porcentaje que espera que disminuya. Quienes esperan que no varíe no suman ni restan.",
      "La brecha es el saldo de las empresas de obra pública menos el de las de obra privada. Cero significa que ambos grupos esperan lo mismo; un valor negativo, que las que dependen del Estado esperan peor que sus pares privadas.",
      "Se promedian los últimos doce meses. La lectura mensual es volátil —salta unos seis puntos de un mes al siguiente— y el promedio móvil deja ver el movimiento de fondo sin perder capacidad de reacción.",
      "La serie se referencia al mes de inicio del horizonte trimestral consultado. La tarjeta también informa su final: no son realizaciones observadas en ese último mes ni fechas de publicación. El promedio exige doce meses consecutivos y la reconstrucción comienza en julio de 2017.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas de la brecha, interpolado entre anclas: +10 puntos porcentuales o más → el más alto; entre 0 y +10 → alto; entre −10 y 0 → moderado; entre −20 y −10 → bajo; menos de −20 → el más bajo. Las anclas se fijaron en números redondos alrededor del cero, que es el valor con significado propio: brecha nula significa igualdad de los saldos de expectativas de los dos grupos; no ausencia de incertidumbre ni de efectos de la política pública.",
      "Desde octubre de 2026 no integra el índice y las bandas de arriba ya no se aplican: se conservan para leer la serie histórica. Mide las expectativas de un solo sector, el de la construcción, y no la relación del empresariado con el Gobierno; la dimensión de sector empresarial queda con la postura pública de la Unión Industrial.",
      "Hasta septiembre de 2026 integró la dimensión de sector empresarial, incorporada en julio de 2026. De agosto a septiembre, mientras la postura de la Unión Industrial estuvo suspendida, absorbió la dimensión entera.",
    ],
    limitaciones: [
      "Las submuestras no constituyen un experimento: pueden diferir en proyectos, financiamiento y exposición al ciclo. Restar sus saldos no identifica el efecto causal del Estado ni elimina esas diferencias.",
      "El vínculo entre expectativas de construcción e incertidumbre de política puede variar entre gobiernos. Las correlaciones se recalculan en el contraste publicado; no identifican su causa. Que el recorte de obra pública forme parte del programa es una explicación posible de esa diferencia, que requiere evidencia adicional.",
      "De lo anterior se sigue el límite de fondo: el indicador mide bien la tensión, pero no distingue cuándo esa tensión es un costo que el Gobierno sufre y cuándo es un precio que decide pagar. El índice lo puntúa como costo. Un lector que quiera evaluar capacidad de gobierno debería leerlo junto con lo que el Gobierno logró en el mismo período, no de forma aislada.",
      "Mide un solo canal de conflicto: el gasto en infraestructura. Sería ciego a una tensión con el agro, la energía o los bancos, y por eso conviene leerlo como lo que es —la relación del Gobierno con el sector que depende de la obra pública— y no como un termómetro del humor empresario en general.",
      "Son expectativas declaradas, no decisiones tomadas. Conviene contrastarlo con el volumen de insumos de construcción efectivamente vendidos: si las expectativas se hunden y las ventas no caen, la tensión es sobre todo discursiva.",
      "La pregunta indaga por el cambio esperado, no por el nivel. Un recorte sostenido termina normalizándose: cuando las empresas se acostumbran al presupuesto nuevo dejan de esperar caídas adicionales y la brecha vuelve a cero aunque la obra pública siga en un piso históricamente bajo.",
      "La encuesta releva grandes empresas constructoras; las pequeñas y las regionales están subrepresentadas.",
      "La fecha de referencia del horizonte no acredita disponibilidad pública en ese mes. La historia se reconstruye retrospectivamente; medir anticipación en tiempo real exige conservar las fechas de publicación de cada edición.",
    ],
    faltantes: "Si la planilla no está disponible, se mantiene el último valor, señalado como desactualizado; sin ningún valor previo, la serie no se calcula. Desde octubre de 2026 no integra el índice, así que su falta no afecta a la dimensión de sector empresarial.",
    revisiones: "El INDEC puede revisar los porcentajes de meses anteriores al ampliarse la muestra respondente. Cada actualización recalcula la serie completa desde el origen, de modo que las revisiones se incorporan solas.",
    cambios: [
      { fecha: "2026-10-26", cambio: "Sale del índice político. Compara las expectativas de las constructoras que trabajan para el Estado con las de las que trabajan para privados: es la lectura de un solo sector, no la relación del empresariado con el Gobierno. Se sigue calculando y su serie se conserva; la dimensión de sector privado queda con la postura pública de la Unión Industrial hasta que se sumen otras cámaras. Con los datos del 26 de octubre de 2026 la brecha puntuaba 71,2 y la postura de la Unión Industrial 40,0: la dimensión pasa de 55,6 a 40,0 y el índice político de 73,8 a 71,6.", adr: "0372" },
      { fecha: "2026-09-08", cambio: "Referencia al inicio del horizonte de expectativas y extremos explícitos en tarjeta. Se recuperan filas históricas que incluían la preposición «de» antes del año y se exige calendario consecutivo para el promedio de doce meses. Se recalculan historia y contrastes; no cambian pesos ni bandas.", adr: "0302" },
      { fecha: "2026-07-19", cambio: "Entra al cinturón como primer indicador de la nueva dimensión de sector privado. Una revisión externa del cinturón señaló que de los tres actores que el índice se propone medir —legisladores, gobernadores y empresarios— el tercero no tenía ningún indicador propio." },
      { fecha: "2026-07-20", cambio: "Al revisar el efecto de la incorporación sobre la validación externa del índice apareció que este indicador se comporta de manera distinta según el gobierno: acompaña a la incertidumbre de política económica con las dos administraciones anteriores y se invierte con la actual. Se decidió mantenerlo puntuando y publicar el hallazgo, en lugar de retirarlo o de reducir su peso para que el número diera mejor. La explicación completa quedó en las limitaciones de esta ficha." },
    ],
  },

  apoyo_empresario: {
    tipo: "indicador",
    id: "apoyo_empresario",
    cinturon: "politica",
    rezago: "Ninguno en la fuente: los comunicados se publican el día en que la cámara los emite. El retraso es el de la clasificación, que hace una persona.",
    fuente: {
      organismo: "Unión Industrial Argentina (UIA) y Asociación de Fábricas Argentinas de Componentes (AFAC)",
      operacion: "Comunicados institucionales fechados de las secciones de prensa de las dos cámaras",
      url: "https://www.uia.org.ar/uia/novedades",
      acceso: "Semiautomático: un proceso diario detecta los comunicados nuevos y los deja pendientes; la clasificación de cada uno la hace una persona.",
    },
    transformaciones: [
      "Cada comunicado se clasifica en dos ejes, con reglas escritas antes de mirar el material: qué dice sobre lo que comenta —respalda, critica o no toma posición— y a quién le habla, que puede ser el Gobierno nacional, el Congreso, una provincia o municipio, la Justicia, o un asunto externo o de la propia entidad.",
      "Sólo entran al cálculo los comunicados dirigidos al Gobierno nacional que respaldan o critican. Los que informan una reunión, un acto institucional, un cambio de autoridades o una condolencia no toman posición y quedan afuera aunque hablen del Gobierno, y también quedan afuera los dirigidos a los otros poderes.",
      "Desde el 27 de octubre de 2026 la industria suma a la Asociación de Fábricas Argentinas de Componentes (AFAC), los autopartistas. Se toma cada nota de su sección de comunicados de prensa desde el 10 de diciembre de 2023 (41), con el texto de la página y del PDF adjunto. Sus informes estadísticos periódicos —«Informe de Actividad», «Comercio Exterior Autopartista» e «Informe de Comercio Exterior»— son la salida de un tablero y no una toma de posición: se archivan sin clasificar por una regla de título (20 de 41).",
      "Cada cámara tiene su saldo de los últimos doce meses: apoyos menos críticas, dividido por el total. Va de −1, si todo fue crítica, a +1 si todo fue apoyo. El indicador es el promedio simple de los saldos de las cámaras con al menos tres pronunciamientos en la ventana —no el saldo de todos los comunicados juntos—: la UIA y AFAC pesan lo mismo, publique cada una mucho o poco, y si una no llega ese mes cuenta la otra.",
      "La serie llega sólo hasta el último mes con todos los comunicados clasificados, de las dos cámaras. Si aparece uno sin clasificar, el mes de ese comunicado y los siguientes no se calculan hasta clasificarlo: el dato queda quieto en el último mes completo, en vez de calcularse sobre lo que se alcanzó a leer.",
      "Un mes sin ningún comunicado que se pronuncie sobre el Gobierno nacional queda sin valor y no se rellena con cero: cero significa que las cámaras apoyaron tanto como criticaron, que es una afirmación distinta de que no se pronunciaron. Ocurre: la serie publicada tiene huecos (septiembre a noviembre de 2025), meses en que ninguna cámara llegó al mínimo de tres pronunciamientos en la ventana.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del saldo, interpolado entre anclas: +0,6 o más → el más alto; entre +0,2 y +0,6 → alto; entre −0,2 y +0,2 → moderado; entre −0,6 y −0,2 → bajo; menos de −0,6 → el más bajo. Las anclas parten en cinco tramos iguales el rango teórico del indicador y se centran en el cero, que es el valor con significado propio: saldo nulo quiere decir que el Gobierno no tiene ni respaldo ni enfrentamiento netos del empresariado organizado.",
      "Integra la dimensión de sector empresarial, con el comercio, el campo y la construcción, sumados el 27 de octubre de 2026. Entre octubre de 2026 y esa fecha fue el único componente, porque salió la brecha de expectativas entre obra pública y obra privada, que medía un solo sector. Estuvo suspendido de agosto a septiembre de 2026 y volvió con ese mismo peso de diseño. El peso vigente está en la composición del índice, arriba.",
    ],
    limitaciones: [
      "Mide lo que una asociación decidió declarar en público, no el humor del empresariado ni la opinión de sus asociados. Una cámara puede callar por conveniencia, y ese silencio no aparece en ninguna parte del indicador.",
      "Son dos cámaras de la industria: la Unión Industrial, la general, y AFAC, la de los autopartistas, que entró el 27 de octubre de 2026 porque cumple el criterio para entrar al perímetro (al menos cuatro pronunciamientos sobre el Gobierno nacional en doce meses calendario). No hay que confundirlo con el otro umbral, que es de cálculo y no de perímetro: para que una cámara aporte su saldo en un mes dado hacen falta al menos tres pronunciamientos en la ventana. El comercio, el campo y la construcción se miden aparte, con su propio indicador; los bancos están clasificados pero no llegan al mínimo, y la tecnología no tiene comunicados de postura.",
      "Varios informes estadísticos de AFAC traen frases críticas sobre la política comercial: como la regla que los archiva mira el título, esas frases no entran. Quedan listados, con las dos lecturas, para poder revisarlos. AFAC se pronuncia poco —cuatro veces en el último año, una de apoyo y tres de crítica—, así que un comunicado más mueve mucho su saldo.",
      "La clasificación no es automática, y por eso el indicador no puede actualizarse solo. Un proceso diario detecta los comunicados nuevos y avisa cada uno como pendiente; mientras haya uno sin clasificar la serie no avanza, y si nadie lo clasifica durante meses el índice marca el dato como desactualizado. La cantidad de pendientes se muestra en la ficha del indicador.",
      "Para verificar que las reglas de clasificación no dejan lugar a la interpretación, cada tanda de comunicados la clasifican por separado dos codificadores independientes que no ven el trabajo del otro. En la pasada completa sobre ciento tres comunicados coincidieron en el 95% de las posturas y en el 94% de los destinatarios; en la tanda de veintidós de septiembre de 2026, en el 91% y el 95%. Los pocos desacuerdos se resuelven con tres criterios generales escritos, no caso por caso.",
      "La ventana de doce meses hace que el indicador describa, en promedio, la situación de seis meses atrás. Un giro brusco en la relación —como el de marzo de 2026— tarda en verse completo.",
    ],
    faltantes: "Si los sitios de las cámaras no responden, el indicador no cambia: se calcula sobre el registro ya clasificado, que está guardado. Lo que se pierde es el aviso de comunicados nuevos.",
    revisiones: "El registro de clasificación está versionado caso por caso: cualquier corrección queda a la vista con su fecha y recalcula la serie completa desde el origen.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Suma a la Asociación de Fábricas Argentinas de Componentes (AFAC), los autopartistas: el indicador pasa a ser el promedio simple del saldo de la Unión Industrial y el de AFAC, como el del campo. Se clasificaron sus 21 comunicados que no son informes estadísticos con dos lectores ciegos, y una persona resolvió los tres desacuerdos. La dimensión de sector privado pasa a cuartos con la construcción. Con los datos del 27 de octubre de 2026 el saldo pasa de −0,40 (sólo la UIA) a −0,45 (UIA −0,40, AFAC −0,50) y el puntaje de 40,0 a 32,5.", adr: "0391" },
      { fecha: "2026-10-27", cambio: "Pasa a compartir la dimensión de sector privado, a partes iguales, con la postura pública del comercio y la del campo, y la tarjeta se llama «Postura pública de la industria». El saldo, la banda y la clasificación no cambian: con los datos del 27 de octubre de 2026 el indicador sigue puntuando 40,0.", adr: "0380" },
      { fecha: "2026-10-26", cambio: "Pasa a ser el único componente de la dimensión de sector privado: sale la brecha de expectativas de la construcción, que medía un solo sector. El saldo, la banda y la clasificación no cambian; la dimensión toma su puntaje entero y pasa de 55,6 a 40,0.", adr: "0372" },
      { fecha: "2026-07-27", cambio: "Entra al cinturón como segundo indicador de la dimensión de sector privado, que hasta ahora tenía uno solo. Una revisión externa había señalado que los empresarios eran el actor peor medido del cinturón." },
      { fecha: "2026-07-27", cambio: "Al verificar la clasificación con dos codificadores independientes se descubrió que los cincuenta y siete comunicados de la Unión Industrial se habían leído sin su texto: el proceso de descarga se quedaba con el menú de navegación del sitio y esos casos se habían clasificado sólo por el título. Se corrigió la descarga y se rehízo la clasificación completa sobre el texto real, descartando la primera. El hallazgo no vino de ninguna verificación automática sino de que los dos codificadores, por separado, avisaron que los textos venían todos iguales." },
      { fecha: "2026-08-25", cambio: "Sale del índice político hasta cerrar el corpus. El saldo −0,429 salía de siete comunicados codificados con catorce detectados sin codificar, y entre esos catorce había apoyos y críticas de peso: el número medía qué se alcanzó a clasificar, no la postura del sector. Libera su 50% de la dimensión de sector privado, que queda con `brecha_obra_publica` como único componente. Se sigue relevando y su serie se sigue publicando. Vuelve al índice con corpus cerrado y publicado, criterios fijados de antemano y doble codificación con control de concordancia.", adr: "0246" },
      { fecha: "2026-09-14", cambio: "Vuelve al índice político con el 50% de diseño de la dimensión de sector privado. Se clasificaron los veintidós comunicados de la Unión Industrial detectados entre abril y septiembre con el mismo protocolo de doble codificación ciega —concordancia de 0,85 en postura y 0,93 en destinatario, por encima del mínimo de 0,70— y el inventario quedó sin pendientes. Con eso el saldo pasó de −0,429 a −0,111: dos de los nuevos respaldan medidas del Gobierno nacional, la reducción de retenciones y la concesión de la Hidrovía. La condición de corpus cerrado que faltaba se fija como regla de cálculo: la serie se detiene en el último mes con todos los comunicados clasificados, y cada comunicado nuevo se avisa como pendiente.", adr: "0310" },
      { fecha: "2026-09-20", cambio: "La Asociación Empresaria Argentina sale del cálculo y el indicador pasa a llamarse por la cámara que efectivamente mide, la Unión Industrial. El motivo es que dejó de publicar comunicados el 31 de marzo de 2026 y el rótulo prometía dos cámaras midiendo una: de los diez comunicados que entraban en el promedio de los últimos doce meses, nueve eran de la Unión Industrial y uno solo de la otra. El recorte tiene un costo y conviene decirlo: la serie pasa de treinta y cuatro meses a treinta y empieza en abril de 2024 en vez de diciembre de 2023, porque la Unión Industrial tiene menos historia relevada. El saldo del mes pasa de −0,20 a −0,333. Queda un punto flojo anotado a propósito: con una sola cámara, nueve de los treinta meses quedan con uno o dos comunicados en su ventana y los primeros dan −1,0 sobre dos, una base demasiado chica para leerla como una postura. Los comunicados de la Asociación Empresaria quedan guardados y clasificados; si vuelve a publicar, vuelve a entrar al cálculo.", adr: "0334" },
      { fecha: "2026-10-07", cambio: "Un mes se publica sólo si su ventana de doce meses tiene al menos tres comunicados computables. Con dos, el saldo sólo puede valer −1, 0 o +1, y así salían los primeros meses: −1,0 sobre dos comunicados. La serie pasa de veintinueve meses a veinte y arranca en agosto de 2024; los meses sin base quedan como huecos en vez de rellenarse. El dato vigente no cambia: agosto de 2026, −0,25.", adr: "0335" },
      { fecha: "2026-09-20", cambio: "Se agrega un aviso para cuando una de las dos cámaras deja de publicar. Al clasificar cuatro comunicados que estaban pendientes se midió de dónde salen los datos que sostienen el saldo, y apareció que la Asociación Empresaria Argentina no emite un comunicado desde el 31 de marzo: ciento setenta y tres días, cuando su pausa más larga hasta entonces había sido de ciento cincuenta y cuatro. De los diez comunicados que entran en el promedio de los últimos doce meses, nueve son de la Unión Industrial y uno solo de la otra cámara. Nada lo advertía: las dos verificaciones que ya existían comprueban que no queden comunicados sin clasificar y que las dos páginas respondan, y una cámara cuya página contesta sin publicar novedades pasa las dos sin activarlas. Desde ahora el sistema avisa cuando el silencio de una cámara supera su propia pausa más larga, un umbral que se calcula solo y es distinto para cada una porque publican a ritmos muy diferentes. El saldo, el peso y la banda no cambian: que una cámara calle es un hecho del mundo y no un error de cálculo, y si el silencio resulta definitivo, cambiar qué mide el indicador será otra decisión.", adr: "0332" },
      { fecha: "2026-08-25", cambio: "Se completa la despublicación. El artefacto crudo del informe lo seguía declarando componente vigente del índice político después de haber salido del índice, porque el colector de Política no marcaba las suspensiones y su respaldo las leía de la tabla de bandas, que a propósito no se borra. Desde ahora todo indicador suspendido se publica como archivo y no como componente: conserva su último valor, su fuente, su fecha y la dimensión donde pesaba, y pierde el estado activo, el peso y el puntaje, que pasan a ser un bloque con el motivo de la suspensión y su condición de reingreso. La marca la pone el generador del informe recorriendo la tabla de suspendidos de cada índice, así que no depende de que cada colector se acuerde.", adr: "0259" },
      { fecha: "2026-10-26", cambio: "Se clasificaron los dos comunicados de la Unión Industrial del 16 y el 21 de octubre (los dos neutros) y se corrigió un error de lectura: el sitio de la cámara parte algunas notas en dos bloques y el colector se quedaba con el más largo. Siete comunicados de mayo a octubre se habían clasificado sobre la mitad de su texto; se volvieron a clasificar enteros, a ciegas y por dos codificadores, y coinciden en todo. Cambia uno: el discurso del Día de la Industria del 2 de septiembre pasa de neutro a crítica al Ejecutivo nacional, porque el texto completo critica la apertura comercial y pide bajar el costo argentino." },
    ],
  },

  apoyo_campo: {
    tipo: "indicador",
    id: "apoyo_campo",
    cinturon: "politica",
    rezago: "Ninguno en la fuente: las notas se publican el día en que la cámara las emite. El retraso es el de la clasificación, que hace una persona.",
    fuente: {
      organismo: "Coninagro, Sociedad Rural Argentina (SRA) y Confederaciones Rurales Argentinas (CRA)",
      operacion: "Notas fechadas de las secciones de prensa de sus sitios",
      url: "https://www.cra.org.ar/prensa/",
      acceso: "Semiautomático: un proceso diario detecta las notas nuevas y las deja pendientes; la clasificación de cada una la hace una persona.",
    },
    transformaciones: [
      "Se toma cada nota publicada en el sitio de las tres cámaras desde el 10 de diciembre de 2023, con su texto completo. Coninagro no separa los comunicados de las notas, así que se toma todo; la SRA conserva archivo sólo desde el 21 de enero de 2025; de la CRA se toma la sección Prensa y no la de noticias de mercado. Los informes estadísticos periódicos de Coninagro —semáforo de economías regionales, relaciones insumo-producto, «Del sueldo al plato», datos de inflación— son la salida de un tablero y no una toma de posición: se archivan sin clasificar, por una regla de título escrita antes de clasificar (92 de 264).",
      "Cada nota se clasifica en dos ejes, con las mismas reglas escritas antes de mirar el material que usan la industria y el comercio: qué dice sobre lo que comenta —respalda, critica o no toma posición— y a quién le habla, que puede ser el Gobierno nacional, el Congreso, una provincia o municipio, la Justicia, o un asunto externo o de la propia entidad.",
      "Sólo entran al cálculo las notas dirigidas al Gobierno nacional que respaldan o critican. Las que informan una reunión, un acto institucional, un cambio de autoridades o una condolencia no toman posición y quedan afuera, igual que las dirigidas a los otros poderes y a las provincias.",
      "Cada cámara tiene su propio saldo de los últimos doce meses: apoyos menos críticas, dividido por el total, de −1 (todo crítica) a +1 (todo apoyo). Una cámara con menos de tres pronunciamientos en la ventana no cuenta ese mes. El indicador es el promedio simple de los saldos de las cámaras que cuentan —no el saldo de todas las notas juntas—: cada entidad vale lo mismo, publique mucho o poco. Un mes en que ninguna cámara llega al mínimo queda sin valor y no se rellena con cero. La serie arranca en enero de 2026, el primer mes cuya ventana cae entera dentro del archivo de la SRA.",
      "La serie llega sólo hasta el último mes con todas las notas clasificadas. Si aparece una sin clasificar, el mes de esa nota y los siguientes no se calculan hasta clasificarla.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del saldo, las mismas que la postura de la industria y del comercio y fijadas antes de ver esta serie: +0,6 o más → el más alto; entre +0,2 y +0,6 → alto; entre −0,2 y +0,2 → moderado; entre −0,6 y −0,2 → bajo; menos de −0,6 → el más bajo.",
      "Integra la dimensión de sector empresarial, junto a la industria, el comercio y la construcción. Se incorporó el 27 de octubre de 2026; el peso vigente está en la composición del índice, arriba.",
    ],
    limitaciones: [
      "Mide lo que tres asociaciones decidieron declarar en público, no el humor de los productores ni la opinión de sus asociados.",
      "El promedio por cámara pone en pie de igualdad a entidades de muy distinto volumen: con los datos del 27 de octubre de 2026, Coninagro (5 pronunciamientos en la ventana) y la SRA (8) pesan tanto como la CRA (39). Sumar todas las notas juntas daría un saldo mucho más negativo, porque la CRA publica más y casi siempre critica. La Federación Agraria no tiene sección de prensa y no está.",
      "Coninagro mezcla comunicados con entrevistas y declaraciones de sus dirigentes, y algunas notas de la CRA son discursos de sus dirigentes en exposiciones rurales; los lectores las clasifican con las mismas reglas, y son las que más desacuerdo generaron.",
      "En 82 notas los dos lectores no coincidieron. Las 13 que decidían el puntaje las resolvió una persona (Juan, el 27 de octubre de 2026); las otras 69 no cambian el puntaje, siguen sin resolver y no cuentan hasta que alguien las resuelva (data/politica/apoyo_campo_desacuerdos.json).",
      "La clasificación no es automática, y por eso el indicador no puede actualizarse solo. Un proceso diario detecta las notas nuevas y avisa cada una como pendiente; mientras haya una sin clasificar la serie no avanza.",
      "Para verificar que las reglas no dejan lugar a la interpretación, las notas las clasificaron por separado dos lectores independientes que no ven el trabajo del otro: coincidieron en el 92% de las posturas y en el 94% de los destinatarios (kappa de 0,85 y 0,90).",
      "La ventana de doce meses hace que el indicador describa, en promedio, la situación de seis meses atrás.",
    ],
    faltantes: "Si los sitios de las cámaras no responden, el indicador no cambia: se calcula sobre el registro ya clasificado, que está guardado. Lo que se pierde es el aviso de notas nuevas.",
    revisiones: "El registro de clasificación está versionado caso por caso: cualquier corrección queda a la vista con su fecha y recalcula la serie completa desde el origen.",
    cambios: [
      { fecha: "2026-12-28", cambio: "Cuando el sitio de la Sociedad Rural rechaza la lectura automática, sus notas se leen con un servicio externo de lectura de páginas. Se agrega una nota del 23 de diciembre que no se había detectado: se dirige a la Justicia y no cambia el valor.", adr: "0453" },
      { fecha: "2026-10-27", cambio: "La dimensión de sector privado pasa de tercios a cuartos al entrar la construcción: pesa 25% interno y 3,5% efectivo del índice político. El saldo y el puntaje no cambian.", adr: "0391" },
      { fecha: "2026-10-27", cambio: "Entra al índice político como tercer componente de la dimensión de sector privado, a partes iguales con la industria y el comercio. Se clasificaron 760 notas de Coninagro, la SRA y la CRA con dos lectores ciegos; las tres cumplen el mínimo de cuatro pronunciamientos dirigidos al Gobierno nacional en doce meses, y una persona resolvió los 13 desacuerdos que decidían el puntaje. El saldo es el promedio simple de los saldos de cada cámara. Con los datos del 27 de octubre de 2026 el saldo es −0,15 (Coninagro −0,20, CRA −0,74, SRA +0,50) y puntúa 55,8: la dimensión pasa de 70,0 a 65,3 y el índice político de 74,3 a 73,6.", adr: "0384" },
    ],
  },

  apoyo_comercio: {
    tipo: "indicador",
    id: "apoyo_comercio",
    cinturon: "politica",
    rezago: "Ninguno en la fuente: los comunicados se publican el día en que la cámara los emite. El retraso es el de la clasificación, que hace una persona.",
    fuente: {
      organismo: "Cámara Argentina de Comercio y Servicios (CAC)",
      operacion: "Comunicados de prensa fechados de la sección «Comunicados de prensa» de su sitio",
      url: "https://www.cac.com.ar/categoria/comunicados-de-prensa",
      acceso: "Semiautomático: un proceso diario detecta los comunicados nuevos y los deja pendientes; la clasificación de cada uno la hace una persona.",
    },
    transformaciones: [
      "Se toma cada comunicado de prensa de la cámara desde el 10 de diciembre de 2023, con su texto completo. Los informes estadísticos periódicos propios —consumo de los hogares, venta ilegal callejera, locales vacíos, comercio con Brasil, firma de paritarias— son la salida de un tablero y no una toma de posición: se archivan sin clasificar. La regla se escribió antes de clasificar y se aplica por título; de 183 comunicados quedan 74 para clasificar.",
      "Cada comunicado se clasifica en dos ejes, con las mismas reglas escritas antes de mirar el material que usa la Unión Industrial: qué dice sobre lo que comenta —respalda, critica o no toma posición— y a quién le habla, que puede ser el Gobierno nacional, el Congreso, una provincia o municipio, la Justicia, o un asunto externo o de la propia entidad.",
      "Sólo entran al cálculo los comunicados dirigidos al Gobierno nacional que respaldan o critican. Los que informan una reunión, un acto institucional, un cambio de autoridades o una condolencia no toman posición y quedan afuera aunque hablen del Gobierno, y también quedan afuera los dirigidos a los otros poderes y a las provincias.",
      "El indicador es el saldo de los últimos doce meses: apoyos menos críticas, dividido por el total. Va de −1, si todo fue crítica, a +1 si todo fue apoyo. Un mes con menos de tres pronunciamientos en la ventana queda sin valor y no se rellena con cero.",
      "La serie llega sólo hasta el último mes con todos los comunicados clasificados. Si aparece uno sin clasificar, el mes de ese comunicado y los siguientes no se calculan hasta clasificarlo.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del saldo, las mismas que la postura de la industria y fijadas antes de ver esta serie: +0,6 o más → el más alto; entre +0,2 y +0,6 → alto; entre −0,2 y +0,2 → moderado; entre −0,6 y −0,2 → bajo; menos de −0,6 → el más bajo. Las anclas parten en cinco tramos iguales el rango teórico del indicador y se centran en el cero, que es el valor con significado propio: saldo nulo quiere decir que el Gobierno no tiene ni respaldo ni enfrentamiento netos de la cámara.",
      "Integra la dimensión de sector empresarial, con la industria, el campo y la construcción. Se incorporó el 27 de octubre de 2026; el peso vigente está en la composición del índice, arriba. El reparto es parejo porque cada sector es un voto, no cada comunicado.",
    ],
    limitaciones: [
      "Mide lo que una asociación decidió declarar en público, no el humor de los comerciantes ni la opinión de sus asociados. Una cámara puede callar por conveniencia, y ese silencio no aparece en ninguna parte del indicador.",
      "Es una sola cámara. La CAC entra porque cumple el mínimo que se fijó para entrar: cuatro pronunciamientos sobre el Gobierno nacional en doce meses. La Confederación Argentina de la Mediana Empresa (CAME) está clasificada y no entra, porque en el último año sólo dos de sus comunicados se pronunciaron sobre el Gobierno nacional, después de veinticuatro en 2024 y 2025; si vuelve a pronunciarse, vuelve a entrar. Quedan sin medir las pymes del interior, que son la base de CAME.",
      "La CAC nunca criticó al Ejecutivo nacional en un comunicado: los veintiún pronunciamientos que le dedicó desde diciembre de 2023 son todos de apoyo. Sus críticas —doce— van dirigidas a las provincias, los municipios, el Congreso, la Justicia o el Fondo Monetario Internacional. Por eso el saldo está en el máximo en toda la serie: no es que la escala esté saturada, sino que la cámara no criticó al Ejecutivo nacional en todo el mandato. La escala sí se movería: con tan pocos pronunciamientos en la ventana, una sola crítica al Gobierno lo bajaría de golpe.",
      "La clasificación no es automática, y por eso el indicador no puede actualizarse solo. Un proceso diario detecta los comunicados nuevos y avisa cada uno como pendiente; mientras haya uno sin clasificar la serie no avanza, y si nadie lo clasifica durante meses el índice marca el dato como desactualizado.",
      "Para verificar que las reglas no dejan lugar a la interpretación, los comunicados los clasificaron por separado dos lectores independientes que no ven el trabajo del otro: coincidieron en el 95% de las posturas y en el 93% de los destinatarios de los 74 de la CAC.",
      "La ventana de doce meses hace que el indicador describa, en promedio, la situación de seis meses atrás.",
    ],
    faltantes: "Si el sitio de la cámara no responde, el indicador no cambia: se calcula sobre el registro ya clasificado, que está guardado. Lo que se pierde es el aviso de comunicados nuevos.",
    revisiones: "El registro de clasificación está versionado caso por caso: cualquier corrección queda a la vista con su fecha y recalcula la serie completa desde el origen.",
    cambios: [
      { fecha: "2026-12-28", cambio: "Se corrigen las fechas de setenta comunicados: el proceso que los lee tomaba la del comunicado siguiente de la lista. La clasificación y el valor vigente no cambian. En la serie aparecen mayo y junio de 2026, que no tenían dato, y dejan de calcularse febrero a julio de 2024, que con las fechas correctas no llegan al mínimo de tres pronunciamientos.", adr: "0452" },
      { fecha: "2026-10-28", cambio: "La ficha aclara que el saldo está en el máximo porque la cámara no criticó al Ejecutivo nacional en todo el mandato, no porque la escala esté saturada. No cambia el cálculo." },
      { fecha: "2026-10-27", cambio: "La dimensión de sector privado pasa a cuartos al entrar la construcción: pesa 25% interno y 3,5% efectivo del índice político. El saldo y el puntaje no cambian.", adr: "0391" },
      { fecha: "2026-10-27", cambio: "Entra al índice político como segundo componente de la dimensión de sector privado, a partes iguales con la postura de la industria. Con los datos del 27 de octubre de 2026 el saldo es +1,0 sobre cuatro comunicados y puntúa 100, contra 40,0 de la industria: la dimensión pasa de 40,0 a 70,0 y el índice político de 71,6 a 75,8. Es el primer paso para sumar cámaras además de la Unión Industrial; el campo y la tecnología quedan para más adelante porque sus cámaras no tienen hoy un archivo completo de comunicados.", adr: "0380" },
    ],
  },

  apoyo_construccion: {
    tipo: "indicador",
    id: "apoyo_construccion",
    cinturon: "politica",
    rezago: "Ninguno en la fuente: las notas se publican el día en que la cámara las emite. El retraso es el de la clasificación, que hace una persona.",
    fuente: {
      organismo: "Cámara Argentina de la Construcción (CAMARCO)",
      operacion: "Notas fechadas de la sección de noticias de su sitio",
      url: "https://www.camarco.org.ar/noticias",
      acceso: "Semiautomático: un proceso diario detecta las notas nuevas y las deja pendientes; la clasificación de cada una la hace una persona.",
    },
    transformaciones: [
      "Se toma cada nota publicada en el sitio de la cámara desde el 10 de diciembre de 2023, con su texto completo (891). La cámara publica todo en un mismo lugar: su indicador mensual, los acuerdos salariales de la construcción, cursos, la revista, la bolsa de trabajo, llamados a licitación y la agenda de sus delegaciones. Lo que no es un comunicado se archiva sin clasificar, por una regla de título y de sección del sitio escrita antes de clasificar (291 notas); quedan 600.",
      "Cada nota se clasifica en dos ejes, con las mismas reglas escritas antes de mirar el material que usan la industria, el comercio y el campo: qué dice sobre lo que comenta —respalda, critica o no toma posición— y a quién le habla, que puede ser el Gobierno nacional, el Congreso, una provincia o municipio, la Justicia, o un asunto externo o de la propia entidad.",
      "Sólo entran al cálculo las notas dirigidas al Gobierno nacional que respaldan o critican. Las que informan una reunión, un acto institucional, un cambio de autoridades o una condolencia no toman posición y quedan afuera, igual que las dirigidas a los otros poderes y a las provincias.",
      "La crónica de un acto ya cubierto por su declaración no se cuenta de nuevo: se cuenta una vez, la declaración. La cámara publica la declaración de cada Consejo Federal y, al día siguiente, la crónica del encuentro, que la repite; la crónica queda marcada en el registro como duplicado de la declaración y no suma.",
      "El indicador es el saldo de los últimos doce meses: apoyos menos críticas, dividido por el total. Va de −1, si todo fue crítica, a +1 si todo fue apoyo. Un mes con menos de tres pronunciamientos en la ventana queda sin valor y no se rellena con cero.",
      "La serie llega sólo hasta el último mes con todas las notas clasificadas. Si aparece una sin clasificar, el mes de esa nota y los siguientes no se calculan hasta clasificarla.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del saldo, las mismas que la postura de la industria, el comercio y el campo, fijadas antes de ver esta serie: +0,6 o más → el más alto; entre +0,2 y +0,6 → alto; entre −0,2 y +0,2 → moderado; entre −0,6 y −0,2 → bajo; menos de −0,6 → el más bajo.",
      "Integra la dimensión de sector empresarial, junto a la industria, el comercio y el campo. Se incorporó el 27 de octubre de 2026; el peso vigente está en la composición del índice, arriba.",
    ],
    limitaciones: [
      "Mide lo que una cámara decidió declarar en público, no el humor de las constructoras ni la opinión de sus asociados. Una cámara puede callar por conveniencia, y ese silencio no aparece en ninguna parte del indicador.",
      "Se pronuncia poco sobre el Gobierno nacional: pocas veces desde diciembre de 2023; los conteos de los últimos doce meses y el mínimo para entrar se ven en la tarjeta. Con tan pocos pronunciamientos un solo comunicado mueve mucho el saldo.",
      "En 42 de las 600 notas los dos lectores no coincidieron. Dos los resolvió una persona (Juan, el 27 de octubre de 2026); los otros 40 no decidían el puntaje de la ventana en la que se clasificaron, siguen sin resolver y no cuentan hasta que alguien los resuelva. Casi todos son discursos de sus delegaciones en actos provinciales.",
      "La clasificación no es automática, y por eso el indicador no puede actualizarse solo. Un proceso diario detecta las notas nuevas y avisa cada una como pendiente; mientras haya una sin clasificar la serie no avanza.",
      "Para verificar que las reglas no dejan lugar a la interpretación, las notas las clasificaron por separado dos lectores independientes que no ven el trabajo del otro: coincidieron en el 99% de las posturas y en el 94% de los destinatarios (kappa de 0,90 y 0,85).",
      "La ventana de doce meses hace que el indicador describa, en promedio, la situación de seis meses atrás.",
    ],
    faltantes: "Si el sitio de la cámara no responde, el indicador no cambia: se calcula sobre el registro ya clasificado, que está guardado. Lo que se pierde es el aviso de notas nuevas.",
    revisiones: "El registro de clasificación está versionado caso por caso: cualquier corrección queda a la vista con su fecha y recalcula la serie completa desde el origen.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Entra al índice político como cuarto componente de la dimensión de sector privado, a partes iguales con la industria, el comercio y el campo. Se clasificaron 600 notas de CAMARCO con dos lectores ciegos; cumple el mínimo de cuatro pronunciamientos dirigidos al Gobierno nacional en doce meses (tres apoyos y una crítica, contando una vez la declaración del 147° Consejo Federal y no su crónica). Con los datos del 27 de octubre de 2026 el saldo es +0,50 y puntúa 92,5: con la industria que suma a la Asociación de Fábricas Argentinas de Componentes (AFAC), la dimensión pasa de 65,3 a 70,2 y el índice político de 75,0 a 75,7.", adr: "0391" },
    ],
  },

  ratio_dnu: {
    tipo: "indicador",
    id: "ratio_dnu",
    cinturon: "politica",
    rezago: "InfoLeg incorpora publicaciones del Boletín Oficial con un rezago que no está garantizado. La fecha de consulta no acredita por sí sola exhaustividad ni tipificación correcta.",
    fuente: {
      organismo: "InfoLeg (Ministerio de Justicia)",
      operacion: "Buscador oficial de normas — listado de decretos de necesidad y urgencia y de leyes, los dos por fecha de publicación en el Boletín Oficial, en los últimos 365 días",
      url: "https://servicios.infoleg.gob.ar/infolegInternet/",
      acceso: "Automático: consultas al buscador oficial sobre la misma ventana. Del lado de las leyes trae el listado completo y lee el resumen de cada una para saber si aprueba un tratado internacional; cuando el listado lo muestra recortado, abre la ficha de la ley. Del lado de los decretos trae el listado completo —paginado— de los que contienen la frase «necesidad y urgencia», más el de todos los decretos del período, mes a mes, para sumar los que el catálogo rotula «Decreto DNU» aunque no digan la frase; abre el texto original de cada candidato para leer con qué tipo se firmó. La tarjeta publica el inventario de los decretos contados y el de las leyes de tratados que se descontaron, con su fecha de publicación.",
    },
    transformaciones: [
      "Ratio = decretos de necesidad y urgencia publicados / leyes publicadas (no sancionadas) en el Boletín Oficial dentro de 365 fechas incluidas: desde la fecha final menos 364 días hasta la fecha final, con ambos extremos incluidos. La convención es publicación en ambos lados, no dictado ni sanción; no se reinicia el conteo en enero.",
      "Del denominador salen las leyes que aprueban o ratifican un tratado, convenio, acuerdo, protocolo o enmienda con otro país o con un organismo internacional. La Constitución reserva esa aprobación al Congreso (artículos 75, inciso 22, y 99, inciso 11): el Poder Ejecutivo no puede hacerlo por decreto, así que contar esas leyes mediría cuántos tratados llegaron al Congreso y no cuánto se legisla por decreto en lugar de por ley. Los convenios de la Nación con las provincias o con la Ciudad de Buenos Aires no son tratados internacionales y siguen contando, igual que las leyes que aprueban operaciones con una contraparte extranjera que no son un instrumento internacional a ratificar: el acuerdo de conciliación con una empresa, el programa con el Fondo Monetario Internacional (una operación de crédito público) o el convenio con Repsol por la expropiación de YPF. La clasificación sale del resumen que publica InfoLeg; si con el resumen completo no se puede saber con quién es el acuerdo, el indicador se corta en vez de suponer.",
      "Un decreto cuenta como de necesidad y urgencia por el TIPO JURÍDICO con el que se firmó, que encabeza su texto original publicado en el Boletín (el identificador empieza con «DNU-», frente a «DECTO-» de un decreto común), no por la frase. La búsqueda por «necesidad y urgencia» es sólo un filtro previo que arma la lista de candidatos: esa frase la dicen también los decretos que prorrogan una intervención dispuesta por uno de necesidad y urgencia, los reglamentarios, los vetos que la citan al fundarse y los decretos comunes que modifican una norma dictada en su momento así. Y hay decretos de necesidad y urgencia que no la dicen, así que a los candidatos se suman los que la grilla de InfoLeg rotula «Decreto DNU». Ese rótulo no decide: es un dato de catálogo y se equivoca en las dos direcciones. Si el texto original se leyó y no trae identificador, decide el rótulo; si no se pudo leer, el indicador se corta. Los decretos con número anterior a 1994 no cuentan: son decretos secretos de antes de la reforma constitucional que creó esta figura, publicados décadas después.",
      "Cuentan todos los decretos de necesidad y urgencia, también los de rutina: los que autorizan la salida o el ingreso de tropas para ejercicios militares y los que tratan los viajes del Presidente. Hasta 2023 esas autorizaciones las daba una ley; que desde entonces salgan por decreto es justamente el reemplazo de la ley que el indicador quiere ver. Los decretos delegados no se suman: se dictan con una autorización previa del Congreso, que fija la materia y el plazo, así que no reemplazan a una ley sino que la ejecutan.",
      "El listado se pagina hasta completar el total que declara el buscador (la grilla devuelve 50 filas por página); si lo acumulado no llega a ese total, el indicador falla en vez de publicar un conteo corto. La única excepción: si se recorrieron todas las páginas que el buscador declara y faltan una o dos filas que no muestra en ninguna, se cuentan las que muestra y queda un aviso en el registro de la corrida.",
      "La serie histórica recalcula esta ventana móvil al cierre de cada mes desde diciembre de 2023, con las mismas reglas y la misma función de conteo que la tarjeta: baja una sola vez las leyes y los decretos de todo el tramo y cuenta cada ventana sobre esa lista. El mes en curso es provisional y termina en el día de consulta; también abarca 365 fechas, pero todavía no representa el cierre de ese mes. No hay un reseteo del conteo en enero.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del ratio, interpolado entre anclas: 0,33 o menos → el más alto; entre 0,33 y 0,77 → alto; entre 0,77 y 1,32 → moderado; entre 1,32 y 2,21 → bajo; más de 2,21 → el más bajo. Estas anclas están ancladas a la práctica histórica anterior al mandato: el relevamiento de la Asociación Civil por la Igualdad y la Justicia (ACIJ) sobre 2011-2024 encontró un decreto de necesidad y urgencia por cada tres leyes, y la escala que salía de ahí se ajustó a cómo cuenta este indicador —por publicación, sin las leyes de tratados y con todos los decretos—: medido así, de 2011 a 2023 hubo algo más de un decreto por cada tres leyes, y los cortes se corrieron en esa misma proporción.",
      "Hasta octubre de 2026 integró la dimensión de poder legislativo del índice del cinturón, junto a la eficacia legislativa, los vetos insistidos por el Congreso, los decretos derogados por el Congreso y la cobertura de cargos de juez. Desde noviembre de 2026 está fuera del índice para revisar su formulación; mientras tanto su peso de diseño lo reparten esos otros cuatro.",
    ],
    limitaciones: [
      "Responde a la pregunta «¿cuánto depende el Gobierno del decreto?», no a «¿le funciona gobernar por decreto?». Cabe la lectura inversa —un Ejecutivo que decreta con éxito está avanzando su plan pese a no tener acompañamiento legislativo—, y el indicador no la mide: un ratio alto baja el puntaje aunque los decretos sigan vigentes. Se eligió la primera lectura porque el cinturón mide capital político en el sentido de capacidad sostenible de gobernar, y la norma dictada por decreto es reversible por el Congreso y por los tribunales de un modo en que la ley no lo es.",
      "La dependencia es una vulnerabilidad real pero latente: la gran mayoría de los decretos de necesidad y urgencia de la gestión nunca se votó en el recinto y sigue vigente. De los que se votaron, el Congreso derogó dos con el rechazo de las dos cámaras —los fondos reservados de inteligencia (septiembre de 2024) y la marina mercante (agosto de 2025)—; el Senado rechazó solo el decreto 70/2023, que siguió vigente, y Diputados aprobó el del acuerdo con el Fondo Monetario Internacional. Los otros cuatro derogados el 21 de agosto de 2025 eran decretos delegados, que no entran en este cociente.",
      "El conteo depende de dos caminos para encontrar candidatos —la frase y el rótulo del catálogo— y del texto original de cada decreto. Un decreto de necesidad y urgencia que no dijera la frase y que InfoLeg rotulara como decreto común quedaría afuera: para verlo habría que abrir el original de todos los decretos. Si el texto original de una norma no se puede leer, el indicador no se actualiza y se mantiene el último valor calculado con el método vigente, señalado como desactualizado; el rótulo decide sólo cuando el original se leyó y no trae su identificador.",
      "Qué ley aprueba un tratado sale de una regla de texto sobre el resumen de InfoLeg, no de una lista oficial. Los casos dudosos —acuerdos con una contraparte extranjera que no son tratados, protocolos cuyo resumen no nombra a la otra parte— se decidieron uno por uno y quedan fijados; uno nuevo que la regla no pueda resolver detiene el indicador hasta decidirlo.",
      "El denominador es chico: con pocas leyes en la ventana, cada ley de más o de menos mueve mucho el cociente, y cuando el Congreso aprueba pocas leyes que no sean tratados el valor sube aunque el número de decretos no cambie.",
      "Depende del formulario del buscador oficial: un rediseño del sitio lo interrumpe hasta adaptarlo.",
      "El buscador no ofrece descarga masiva: para encontrar los decretos rotulados como de necesidad y urgencia hay que listar todos los decretos mes a mes, y para la serie eso son varios cientos de consultas por corrida, no un volcado único como el de otros portales de datos abiertos.",
    ],
    faltantes: "Si la consulta falla, se mantiene el último valor disponible, señalado como desactualizado, siempre que se haya calculado con el método vigente; un valor anterior al cambio de método no se arrastra: el indicador queda sin dato hasta el primer cálculo nuevo. Sin ningún valor utilizable, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "Los conteos se reconsultan en cada actualización. Las cargas tardías o correcciones del catálogo pueden revisar los valores; la consulta automática no garantiza detectar errores de rótulo ni omisiones del filtro textual.",
    cambios: [
      { fecha: "2026-11-15", cambio: "Mientras siga fuera del índice, su peso en poder legislativo (25%) pasa entero a la eficacia legislativa, que queda como la medida de si se gobierna por ley o por decreto; la cobertura de cargos de juez, los vetos insistidos y los decretos derogados conservan el suyo. Si vuelve, recupera su 25%.", adr: "0429" },
      { fecha: "2026-11-12", cambio: "Sale del índice político para revisar su formulación, por decisión de la dirección del Monitor. Se sigue calculando y su serie y su escala se conservan. Su peso en poder legislativo pasa a repartirse entre la eficacia legislativa, la cobertura de cargos de juez, los vetos insistidos y los decretos derogados. Con el dato del 7 de noviembre de 2026 (2,64 decretos por ley) puntuaba 10, el piso de la escala, así que su salida sube el índice político.", adr: "0426" },
      { fecha: "2026-11-04", cambio: "Pasa de 23% a 25% de poder legislativo, que suma la cobertura de cargos de juez y deja la producción legislativa: junto con la eficacia legislativa es lo que dice si se gobierna por ley o por decreto. En el índice político sube de 5,2% a 9,7%.", adr: "0422" },
      { fecha: "2026-10-29", cambio: "Las leyes que aprueban tratados, convenios o protocolos con otros países u organismos internacionales dejan de contar en el denominador: un tratado sólo lo puede aprobar el Congreso, así que no hay decreto que reemplace a esa ley. Se suman los decretos de necesidad y urgencia que no dicen esa frase y que la búsqueda de texto no encontraba (26 entre 2011 y 2019, ninguno desde septiembre de 2019). Los cortes del puntaje se escalan a la referencia 2011-2023 medida con la misma regla (313 decretos sobre 872 leyes, 0,36): pasan de 0,3 · 0,7 · 1,2 · 2 a 0,33 · 0,77 · 1,32 · 2,21. Con la ventana del 29 de octubre de 2026 el cociente pasa de 1,16 (37 decretos sobre 32 leyes) a 2,64 (37 sobre 14: de 31 leyes publicadas, 17 aprueban tratados) y el puntaje del componente, de 57 a 10.", adr: "0415" },
      { fecha: "2026-10-28", cambio: "Un decreto cuenta como de necesidad y urgencia por el tipo con el que se firmó, que figura en el encabezado de su texto original, y no por el rótulo del catálogo de InfoLeg, que trataba como comunes a tres decretos de necesidad y urgencia (presupuesto, septiembre de 2026; ejercicios militares y agua potable, julio de 2025). La ventana actual suma uno (de 36 a 37 sobre 32 leyes); en la serie, suman dos los cierres de julio de 2025 a junio de 2026 y uno los de septiembre y octubre de 2026.", adr: "0410" },
      { fecha: "2026-10-28", cambio: "El rótulo aclara que cuenta decretos y leyes publicados en el Boletín Oficial y la ficha explica la diferencia con «Producción legislativa del Congreso», que cuenta leyes sancionadas. No cambia el cálculo." },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Decretos de necesidad y urgencia por ley», sin siglas. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "Se corrige el día adicional que introducían los extremos inclusivos. Se contrastan el inventario completo de decretos y los originales; se retiran garantías de actualización y detección que la fuente no asegura.", adr: "0307" },
      { fecha: "2026-05", cambio: "Entra al cinturón en reemplazo del índice de confianza en el gobierno (UTDT): el cinturón mide capacidad de gobernar, no popularidad." },
      { fecha: "2026-06-30", cambio: "Serie anual desde 2020 para dar contexto histórico al ratio del año en curso." },
      { fecha: "2026-07-07", cambio: "Pasa a puntuar dentro del índice político (índice paramétrico de cinco dimensiones ponderadas), en la dimensión de poder legislativo — antes el cinturón promediaba en partes iguales las tensiones de sus indicadores." },
      { fecha: "2026-07-19", cambio: "Se explicita en la ficha qué pregunta responde el indicador y cuál es la lectura contraria, a pedido de una revisión externa del cinturón. El cálculo y las anclas no cambian. Se evaluó además incorporar un indicador separado de éxito de ejecución por decreto y se descartó con datos: como el 95% de los decretos nunca se vota, esa medida quedaría permanentemente cerca del 100% y no distinguiría nada." },
      { fecha: "2026-07-15", cambio: "El cociente pasó de acumulado del año calendario (un punto por año, reseteaba en enero) a ventana móvil de 365 días (un punto por mes, comparable mes a mes). Las anclas del puntaje NO cambiaron: siguen ancladas a la práctica histórica 2011-2024, no al rango observado bajo esta gestión." },
      { fecha: "2026-08-25", cambio: "Los DNU se cuentan por el tipo jurídico que declara InfoLeg (`Decreto DNU`) y no por la coincidencia textual de «necesidad y urgencia», que aparece también en decretos que no son DNU —prórrogas de intervenciones, reglamentarios, un veto—. En la ventana auditada eran 37 y se contaban 48: el ratio pasa de 1,92 a 1,48. Los dos lados usan publicación en el Boletín Oficial. La serie mensual se rehízo con el mismo filtro.", adr: "0241" },
      { fecha: "2026-08-25", cambio: "La ficha, la fórmula y la descripción pública se sincronizan con el cálculo que efectivamente corre. Decían «DNU dictados / leyes sancionadas» y describían la búsqueda textual descartada; ahora dicen lo único que el indicador hace: DNU publicados sobre leyes publicadas en el Boletín Oficial, ventana móvil de 365 días, con los DNU identificados por el tipo jurídico de la grilla. Ningún valor cambia — cambia lo que el texto afirma que se midió.", adr: "0263" },
    ],
  },

  conflictividad_nacional: {
    tipo: "indicador",
    id: "conflictividad_nacional",
    cinturon: "politica",
    rezago: "El agregado de Armed Conflict Location & Event Data (ACLED) se publica semanalmente y los eventos más recientes se cargan con algunos días de rezago; por eso el mes en curso se excluye del cálculo hasta que cierra.",
    fuente: {
      organismo: "ACLED — Armed Conflict Location & Event Data",
      operacion: "Agregado semanal de eventos por provincia para América Latina — eventos de protesta y disturbios (Protests y Riots) en la Argentina",
      url: "https://acleddata.com",
      acceso: "Automático: descarga el archivo agregado semanal con la cuenta académica del proyecto y suma los eventos de las 24 jurisdicciones. Atribución: datos de ACLED.",
    },
    transformaciones: [
      "Suma los eventos de protesta y disturbios del agregado semanal de todo el país. Cada semana va del sábado al viernes y se asigna al mes de su sábado inicial.",
      "Acumula los últimos doce grupos mensuales completos según el viernes final cubierto por el archivo. Exige calendario consecutivo y base completa; no trata la fecha del sábado como si fuera el final de la cobertura.",
      "Calcula la variación porcentual contra los grupos de semanas iniciadas en 2023. Un valor negativo indica menos eventos registrados con esa misma convención que en la base.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas de la variación, interpolado entre anclas: −30% o menos → el más alto; entre −30% y −15% → alto; entre −15% y +15% → moderado (un año normal); entre +15% y +30% → bajo; más de +30% → el más bajo. Los cortes salen de la historia previa al mandato: la variación interanual de las ventanas de doce meses de 2020 a 2023 tiene un desvío de 14,7 puntos, así que ±15% es un desvío y ±30% son dos. Con −27,2% en septiembre de 2026 puntúa 94,4.",
      "Integra la dimensión de conflicto social, junto con la intensidad laboral oficial.",
    ],
    limitaciones: [
      "Cuenta eventos, no personas: una marcha multitudinaria y una concentración chica pesan igual — es una medida de frecuencia del conflicto, no de su masividad.",
      "La base de comparación es fija (el total de 2023): a medida que pasa el tiempo, la referencia envejece — el mismo criterio declarado que usa el índice de impacto social con su base de fin de 2023.",
      "La cobertura de ACLED para la Argentina es confiable desde 2020; los años anteriores registran menos eventos por expansión de la propia cobertura, no por menor conflictividad — por eso ni las bandas ni el gráfico usan datos previos a la base.",
      "Depende de la cobertura de prensa que releva ACLED: eventos sin cobertura periodística no entran al registro.",
      "Parte de la caída del mandato podría ser tendencia previa: 2022 y 2023 ya sumaban alrededor de un 10% menos de eventos que 2020 y 2021, así que la conflictividad registrada venía bajando antes de diciembre de 2023 y la comparación contra 2023 no separa esa inercia de lo que cambió después.",
      "La historia previa con la que se fijan los cortes son sólo cuatro años (2020-2023) y tienen la pandemia adentro. Una caída de eventos registrados también puede deberse a menor cobertura de prensa y no a menos conflicto: la de 2024 coincide con el balance oficial de bloqueos, pero 2025-2026 no se contrastó.",
      "Las semanas que cruzan de mes o año se asignan enteras a su inicio. Los grupos mensuales no son conteos exactos por fecha del evento: obtenerlos exige microdatos diarios. La base y la ventana usan la misma convención semanal.",
    ],
    faltantes: "Si falla la descarga semanal, se usa el último archivo guardado, marcado como desactualizado y conservando su fecha de obtención. También se advierte si el corte cubierto supera treinta días de antigüedad. Sin archivo utilizable, el indicador queda fuera y su peso se renormaliza.",
    revisiones: "ACLED revisa y completa semanas recientes en cada publicación; el acumulado de 12 meses se recalcula completo desde el archivo en cada actualización y absorbe esas revisiones automáticamente.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La ficha declara que 2022 y 2023 ya venían por debajo de 2020 y 2021, así que parte de la caída del mandato podría ser tendencia previa. No cambia el cálculo." },
      { fecha: "2026-10-28", cambio: "En la tarjeta de rezago del índice político pasa de 6 a 7 meses: a la mitad de la ventana se le suma el mes en curso, que queda afuera hasta que cierra. No cambia el valor ni el puntaje.", adr: "0399" },
      { fecha: "2026-07-11", cambio: "Incorporado como la medida de la dimensión de conflicto social: eventos de protesta y disturbios de todo el país. Reemplaza a la medición anterior basada en los informes del Centro de Economía Política Argentina (CEPA), que no permitía una serie mensual comparable." },
      { fecha: "2026-09-08", cambio: "Week es el sábado inicial, no el final de la cobertura. Se incorpora agosto, ya cubierto hasta el viernes 4-sep, y se comparte el calendario entre tarjeta e historia. Se explicita la agrupación por inicio de semana y se conserva el sello del archivo cuando falla la descarga.", adr: "0303" },
      { fecha: "2026-08-21", cambio: "Conserva 60% de conflicto social al incorporarse las jornadas individuales no trabajadas como segunda pata de intensidad laboral.", adr: "0232" },
      { fecha: "2026-10-27", cambio: "Escala nueva: los cortes pasan de −32 · −29 · −26 · −15%, que salían del rango del propio mandato (con ellos, cualquier año de 2020 a 2023 habría puntuado 10), a −30 · −15 · +15 · +30%, uno y dos desvíos de la variación previa al mandato. Con el dato de septiembre de 2026 el componente pasa de 63,9 a 94,4.", adr: "0390" },
    ],
  },

  jornadas_individuales_no_trabajadas_12m: {
    tipo: "indicador",
    id: "jornadas_individuales_no_trabajadas_12m",
    cinturon: "politica",
    rezago: "La Secretaría de Trabajo actualiza la planilla mensual con alrededor de dos a tres meses de rezago.",
    fuente: {
      organismo: "Secretaría de Trabajo, Empleo y Seguridad Social",
      operacion: "Estadísticas de conflictos laborales — evolución mensual de conflictos con paro, huelguistas y jornadas de paro",
      serie: "Cuadro C1, total de jornadas de paro",
      url: "https://www.argentina.gob.ar/trabajo/estadisticas/relaciones-laborales/conflictos-laborales",
      acceso: "Automático: descubre y lee la planilla XLSX vigente publicada en la página oficial.",
    },
    transformaciones: [
      "Toma el total mensual nacional de jornadas individuales no trabajadas: cantidad de huelguistas multiplicada por la duración de los paros.",
      "Suma los últimos doce meses. La propia metodología de la fuente autoriza esta suma; no se suman conflictos ni huelguistas porque podrían repetirse entre meses.",
      "Exige meses consecutivos y únicos y jornadas finitas no negativas. Un hueco o duplicado impide calcular la serie; doce filas no sustituyen doce meses calendario. Se conservan eventuales fracciones de jornada publicadas por la fuente.",
      "Menos jornadas significa menos tensión. Los cortes son 4,0 · 5,9 · 7,6 · 9,1 millones: los percentiles 5, 25, 50 y 75 de las 204 ventanas de doce meses anteriores al mandato (diciembre de 2006 a noviembre de 2023). El 100 queda para un año tan calmo como el 5% más calmo de esa historia, que fue el de la pandemia. Entre corte y corte el puntaje se interpola, así que medio millón de jornadas más sobre el dato de julio de 2026 lo baja unos 6 puntos (de 87 a 81).",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 4.000.000", puntaje: 100 },
        { banda: "4.000.000 – 5.900.000", puntaje: 85 },
        { banda: "5.900.000 – 7.600.000", puntaje: 65 },
        { banda: "7.600.000 – 9.100.000", puntaje: 40 },
        { banda: "> 9.100.000", puntaje: 10 },
      ],
      puntos: [[4000000, 100], [4950000, 85], [6750000, 65], [8350000, 40], [9100000, 10]],
      unidadCorta: "jornadas en 12 meses",
    },
    incidenciaTexto: [
      "Integra la dimensión de conflicto social; el registro de protestas de ACLED (Armed Conflict Location & Event Data) conserva el mayor peso por cubrir también protestas y disturbios no laborales.",
      "Con 4,82 millones de jornadas a julio de 2026 puntúa 87: por debajo de la mediana de 2006-2023, pero no en el piso de la historia. No reemplaza a ACLED: mide intensidad laboral, no toda la conflictividad callejera.",
    ],
    limitaciones: [
      "La cantidad de huelguistas es una estimación construida a partir de múltiples fuentes, no un padrón administrativo exhaustivo.",
      "No captura protestas sin paro ni conflicto social fuera de las relaciones laborales; esa cobertura corresponde a ACLED.",
      "Los paros generales de las centrales sindicales casi no se ven en la serie. En los cuatro meses con paro general de la Confederación General del Trabajo (CGT) durante el mandato (enero y mayo de 2024, abril de 2025 y febrero de 2026), las jornadas del mes quedaron por debajo de la mediana de ese mismo mes en 2006-2023 (sin contar los meses con paro general) en dos casos, y en otro la superaron en apenas 27.000; sólo en mayo de 2024 la superaron en unas 450.000. Ninguna escala puede hacer visible lo que la fuente no registra: un paro general mueve este componente sólo en la medida en que la Secretaría de Trabajo lo cuente.",
      "Se usa el nivel absoluto. El crecimiento de largo plazo de la población asalariada puede moverlo aun con una propensión al paro estable; conviene reevaluar una tasa por trabajador cuando exista una serie oficial mensual compatible.",
    ],
    faltantes: "Si la página o la planilla no responden, el colector mantiene el último valor publicado como desactualizado y la serie conserva sus puntos previos.",
    revisiones: "La planilla oficial se relee completa y las revisiones de meses anteriores se incorporan automáticamente.",
    cambios: [
      { fecha: "2026-10-28", cambio: "En la tarjeta de rezago del índice político pasa de 6 a 9 meses: a la mitad de la ventana de doce meses se le suman los tres meses que tarda en publicarse la planilla. No cambia el valor ni el puntaje.", adr: "0399" },
      { fecha: "2026-10-28", cambio: "La tabla de colores muestra el tramo rojo (desde 8,85 millones), que faltaba por un error del motor en los tramos abiertos; los números del «¿por qué este color?» llevan separador de miles. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-08-21", cambio: "Incorporado como segunda pata de conflicto social para medir tamaño y duración de los paros, con 40% interno; ACLED conserva 60%." },
      { fecha: "2026-09-08", cambio: "La suma exige continuidad mensual y valores válidos. Se corroboran las doce filas originales que suman 4.760.195 jornadas hasta mayo de 2026; no cambia el valor publicado.", adr: "0295" },
      { fecha: "2026-10-27", cambio: "Escala nueva: los cortes pasan de 5,0 · 6,5 · 8,0 · 10,0 millones a 4,0 · 5,9 · 7,6 · 9,1 millones, los percentiles 5, 25, 50 y 75 de las ventanas de doce meses anteriores al mandato. Con la escala vieja el componente marcaba 100 en la mitad de los meses de la gestión y no se movía; ahora va de 71 a 97. Con el dato de julio de 2026 pasa de 100 a 87, la dimensión de conflicto social de 78,3 a 73,1 y el índice político de 73,6 a 73,1.", adr: "0388" },
    ],
  },

  iaf_transferencias: {
    tipo: "indicador",
    id: "iaf_transferencias",
    cinturon: "politica",
    rezago: "Compara los últimos 12 meses con los 12 anteriores y termina en el último mes que tiene índice de precios al consumidor (IPC) publicado: unos 45 días de rezago del Instituto Nacional de Estadística y Censos (INDEC), más lo que tarde Hacienda en subir la planilla del mes (la planilla suele llegar antes que el IPC, que es el que fija el último mes).",
    fuente: {
      organismo: "Ministerio de Economía (Secretaría de Hacienda); deflactor: Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "RON — recursos de origen nacional girados a las jurisdicciones, planilla mensual consolidada (una hoja por mes), con el archivo anual oficial como ancla de unidad; deflactor: IPC nacional del INDEC",
      serie: "informacion_consolidada_<año>.xlsx (mensual) · serie_ron_2003_2025.csv (ancla anual) · IPC nivel general 148.3_INIVELNAL_DICI_M_26 vía API de Series de Tiempo (datos.gob.ar)",
      url: "https://www.argentina.gob.ar/economia/sechacienda/asuntosprovinciales/ron",
      acceso: "Automático: resuelve desde la página oficial la planilla consolidada de cada año (el nombre del archivo no es estable), suma en cada hoja mensual las filas de jurisdicción y deflacta con el IPC del INDEC obtenido por API.",
    },
    transformaciones: [
      "Universo: lo girado a las jurisdicciones —Provincias, Ciudad de Buenos Aires y Fondo Compensador—, incluida la compensación del Consenso Fiscal, que el cuadro publica en su propia columna y sí forma parte de lo transferido (sin ella el total no cierra contra el archivo anual). Quedan afuera las porciones que se quedan en la Nación: Tesoro Nacional, Seguridad Social y Fondo A.T.N. Es ejecución, no presupuesto: lo que la Nación giró en cada mes.",
      "Deflación mes a mes: cada flujo mensual se divide por el índice IPC nacional de su propio mes, con base común diciembre de 2016 = 100, antes de sumarse. La variación real es el cociente entre ambas sumas a precios comparables menos uno. Un promedio anual simple de precios puede sesgar el resultado cuando los flujos no se distribuyen uniformemente. El deflactor implícito es (1 + variación nominal) / (1 + variación real) − 1, con tasas expresadas como fracción; no es la resta entre ambas tasas. La tarjeta publica ese deflactor para permitir reproducir la cuenta.",
      "Ventana: los 12 meses móviles que terminan en el último mes con IPC publicado, contra los 12 meses previos. Sólo hay ventana si los 24 meses tienen planilla e IPC, de modo que nunca se compara un tramo incompleto contra uno entero. La planilla puede traer un mes más que el IPC; ese mes todavía no entra.",
      "Las hojas mensuales pasaron de miles a millones de pesos entre 2022 y 2023 sin declararlo en ningún lado. El archivo anual oficial, que cubre 2003-2025 en una sola unidad, hace de ancla: el factor entre ambos tiene que ser exactamente una potencia de mil y el residuo, menor al 1%. Si no lo es, el cálculo falla en vez de publicar una variación armada sobre dos unidades distintas.",
      "En el gráfico hay un punto por mes, ubicado en el último mes de la ventana: el valor de diciembre de 2025 es la variación del año 2025 completo contra 2024 (igual que antes); el de agosto de 2026 compara septiembre 2025–agosto 2026 con septiembre 2024–agosto 2025.",
      "El archivo anual oficial, que sólo llega hasta 2025, ancla la unidad de cada año cerrado. El año en curso no está en él: hereda la unidad del anterior y el cálculo se detiene si el nivel mensual no es compatible (un cambio de miles a millones no pasa por inflación).",
    ],
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice: su valor no se convierte en puntaje ni pesa en la dimensión de alianzas territoriales. La escala con que puntuaba hasta entonces se conserva para leer la serie histórica con la misma regla con que se construyó: El puntaje del índice se asigna por bandas de la variación real, interpolado entre anclas, hasta septiembre de 2026: más de +10% → el más alto; entre 0% y +10% → alto; entre −10% y 0% → moderado; entre −20% y −10% → bajo; −20% o menos → el más bajo.",
      "Hasta septiembre de 2026 integró la dimensión, junto al alineamiento de senadores por provincia y la adhesión provincial al Régimen de Incentivo para Grandes Inversiones (RIGI). Su lugar pasó íntegro a la medida de transferencias no automáticas, que reemplaza a ésta: la reunión del 26 de octubre decidió medir lo que la Nación gira por decisión y no lo que a las provincias les corresponde por ley.",
    ],
    limitaciones: [
      "Una ventana de 12 meses promedia lo ocurrido: un giro de pocas semanas se diluye y la medida describe, en promedio, lo de hace unos seis meses. Mira la tendencia, no el último mes.",
      "Compara contra un año que puede traer su propia irregularidad: la variación hereda ese efecto de base durante los doce meses siguientes.",
      "Depende del formato del cuadro consolidado: la columna del total y los rótulos de fila se localizan por encabezado y no por posición —el cuadro fue ganando columnas con los años y los rótulos viejos venían espaciados letra por letra—, pero un rediseño de la planilla interrumpe el indicador hasta adaptarlo.",
      "Mide el flujo fiscal hacia las provincias — una aproximación parcial a la relación política con los gobernadores.",
      "La serie cubre las transferencias automáticas (coparticipación neta, financiamiento educativo, leyes especiales y compensaciones del Consenso Fiscal); no incluye los giros discrecionales —las transferencias no automáticas—, que otros informes agregan por separado.",
    ],
    faltantes: "Si la descarga falla, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "Se recalcula completo desde la fuente en cada actualización: revisiones del archivo oficial o del IPC se absorben automáticamente.",
    cambios: [
      { fecha: "2026-05", cambio: "Incorporado al cinturón político como medida de la armonía fiscal entre la Nación y las provincias." },
      { fecha: "2026-06-30", cambio: "El deflactor pasó de una proyección fija al índice IPC oficial del INDEC: la variación real publicada se corrigió de +1,8% a +7,0%." },
      { fecha: "2026-07-07", cambio: "Pasa a puntuar dentro del índice político (índice paramétrico de cinco dimensiones ponderadas), en la dimensión de alianzas territoriales — antes el cinturón promediaba en partes iguales las tensiones de sus indicadores." },
      { fecha: "2026-07-15", cambio: "El deflactor pasó de la variación diciembre contra diciembre a la inflación promedio anual, el criterio correcto para sumas anuales de flujos y el que usan los análisis fiscales de referencia — con inflación en baja, la punta de diciembre subdeflactaba: la variación real de 2025 se corrigió de +7,0% a un valor en línea con los informes externos (alrededor de 0 a +2% real)." },
      { fecha: "2026-07-15", cambio: "Se excluyeron del cálculo las porciones del archivo oficial que no son transferencias a provincias (Tesoro Nacional, Seguridad Social, Fondo de Aportes del Tesoro Nacional): el nivel anual pasó a coincidir con los informes fiscales de referencia (alrededor de $60 billones en 2025) y la variación quedó medida solo sobre lo que efectivamente reciben las jurisdicciones." },
      { fecha: "2026-08-25", cambio: "Cada flujo mensual se deflacta por el IPC de su propio mes antes de sumarse, en vez de dividir el cociente de dos sumas nominales por un único IPC promedio anual. Los montos pasan a salir de la planilla mensual consolidada de Hacienda, que reconcilia peso por peso con la planilla anual. 2025 pasa de +0,8% a +1,6% real, que es lo que informan el Instituto Argentino de Análisis Fiscal (IARAF) y Politikon. La serie 2018-2025 se rehízo entera: se mueve poco en años de inflación pareja y hasta 1,5 puntos en los de inflación cambiante.", adr: "0239" },
      { fecha: "2026-08-25", cambio: "La fórmula y la ficha se sincronizan con esa deflación. Seguían describiendo una suma anual dividida por un IPC promedio —el método reemplazado— y la fuente anual que dejó de usarse. Ahora quedan explícitos los cinco términos del contrato: qué jurisdicciones entran (Provincias, Ciudad de Buenos Aires y Fondo Compensador, con la compensación del Consenso Fiscal) y cuáles no, qué clase de transferencia (automáticas, no discrecionales), la ventana (dos años calendario completos), el deflactor (IPC nacional del INDEC, mes a mes) y la base común a la que se llevan los doce flujos antes de sumarse. Ningún valor cambia.", adr: "0263" },
      { fecha: "2026-09-08", cambio: "El cotejo de los 24 flujos originales reproduce 1,6365% real para 2025 y coincide con 1,6% de la Oficina de Presupuesto del Congreso (OPC). Se aclara que el deflactor implícito es un cociente, no la resta de tasas; el cálculo ya usaba la fórmula correcta." },
      { fecha: "2026-10-10", cambio: "Pasa de comparar el último año calendario cerrado contra el anterior (el dato se quedaba en diciembre de 2025, con diez meses de rezago) a los últimos 12 meses móviles contra los 12 previos, con fecha en el último mes con IPC publicado (agosto de 2026: −1,8% real). La planilla de Hacienda ya traía enero a septiembre de 2026. Es la misma escala y las mismas bandas: el valor de diciembre coincide con el anual de antes. La serie pasa de un punto por año a uno por mes.", adr: "0353" },
      { fecha: "2026-10-27", cambio: "Sale del índice político: mide transferencias automáticas (coparticipación y fondos de ley del RON), que son lo que a las provincias les corresponde y no una decisión de la Nación. Lo reemplaza, con el mismo peso, la medida de transferencias no automáticas (Aportes del Tesoro Nacional y transferencias por programa, de Presupuesto Abierto). La serie y las bandas se conservan.", adr: "0378" },
    ],
  },

  transferencias_no_automaticas: {
    tipo: "indicador",
    id: "transferencias_no_automaticas",
    cinturon: "politica",
    rezago: "Suma los últimos 12 meses, que terminan en el último mes cerrado que tiene IPC publicado: el devengado de un mes queda en Presupuesto Abierto a fin de ese mes (el mes en curso viene parcial y no se usa) y el índice de precios al consumidor (IPC) del Instituto Nacional de Estadística y Censos (INDEC) llega unos 45 días después, que es el que fija el último mes.",
    fuente: {
      organismo: "Ministerio de Economía (Presupuesto Abierto); deflactor: Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Crédito devengado por mes de impacto presupuestario, inciso 5 (transferencias), partidas principales 7 (a instituciones provinciales y municipales, gastos corrientes) y 8 (ídem, de capital); deflactor: IPC nacional del INDEC",
      serie: "API de Presupuesto Abierto, endpoint /api/v1/credito (consulta por ejercicio, filtro inciso_id = 5, columnas mes de impacto, jurisdicción, programa, actividad, partida principal y crédito devengado) · IPC nivel general 148.3_INIVELNAL_DICI_M_26 vía API de Series de Tiempo (datos.gob.ar)",
      url: "https://www.presupuestoabierto.gob.ar/",
      acceso: "Automático con token de la API de Presupuesto Abierto: una consulta por ejercicio desde 2023, el filtro por partida principal se aplica del lado del cálculo (la API no admite listas de valores) y el IPC se obtiene por API.",
    },
    transformaciones: [
      "Universo: lo que la Nación devenga como transferencia a gobiernos provinciales y municipales por decisión —los Aportes del Tesoro Nacional (ATN), las transferencias corrientes por programa (educación, salud, asistencia financiera, energía, entre otros) y las de capital (obra pública, infraestructura, agua)—. La coparticipación y el resto del RON no pasan por el presupuesto como gasto, porque se detraen de la recaudación antes de girarse: por construcción no están en esta consulta.",
      "Se excluyen cuatro partidas de esas mismas cuentas que tampoco son una decisión sobre las provincias: la coparticipación de la Ciudad de Buenos Aires fijada por la Ley 27.606 y luego por el fallo de la Corte (programa 67 de Obligaciones a cargo del Tesoro), el Fondo Nacional de Incentivo Docente (por ley), las transferencias a las cajas previsionales provinciales (cobertura de déficit por convenio) y el funcionamiento de los hospitales nacionales (Garrahan, El Cruce, Servicio de Atención Médica Integral para la Comunidad). Se identifican por programa o por la descripción de la actividad, porque la jurisdicción cambia con cada reorganización de ministerios (los ATN estuvieron en el Ministerio del Interior y en 2025 en la Jefatura de Gabinete).",
      "Deflación mes a mes: cada flujo mensual se divide por el IPC nacional de su propio mes, con base común diciembre de 2016 = 100, antes de sumarse. La variación real es el cociente entre la suma de la ventana y la de los doce meses de 2023, las dos a precios comparables, menos uno. El detalle de la tarjeta expresa los dos totales a precios del último mes de la ventana.",
      "Ventana y base: los 12 meses móviles que terminan en el último mes cerrado con IPC publicado, contra el total de 2023, una base fija anterior al mandato (la misma lectura que la conflictividad social). Sólo hay punto si la ventana y la base tienen devengado e IPC en todos sus meses; el mes en curso queda afuera porque está a medias. El gráfico tiene un punto por mes, ubicado en el último mes de la ventana, desde diciembre de 2023, que es la base misma y vale cero.",
      "Quedan afuera los adelantos financieros y anticipos transitorios del Tesoro a las provincias: son operaciones financieras que se dictan por decreto individual en el Boletín Oficial y no existe una serie mensual consolidada que las agrupe, ni en Presupuesto Abierto.",
    ],
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde noviembre de 2026 el indicador no integra el índice político: se retiró para revisar su formulación. Su valor no se convierte en puntaje ni pesa en la dimensión de alianzas territoriales. Se sigue calculando y su serie se conserva; la escala de abajo es la que se aplicó hasta octubre de 2026.",
      "El puntaje del índice se asigna por bandas de la variación real contra 2023, interpolado entre anclas: más de +72% → el más alto; entre +36% y +72% → alto; entre −36% y +36% → moderado (un año normal); entre −72% y −36% → bajo; −72% o menos → el más bajo. Más giro discrecional se lee como más recurso de negociación puesto en juego.",
      "Los cortes salen de la historia previa al mandato: la variación interanual real de las 61 ventanas de doce meses de noviembre de 2018 a noviembre de 2023 tiene un desvío de 35,9 puntos, así que ±36% es un desvío y ±72% son dos. No se miró el período de la gestión para elegirlos.",
      "Hasta octubre de 2026 integró la dimensión de alianzas territoriales del índice del cinturón, junto al alineamiento de senadores por provincia y la adhesión provincial al Régimen de Incentivo para Grandes Inversiones (RIGI), con el mismo peso de diseño que tenía la medida de transferencias automáticas a la que reemplazó. Mientras está fuera, ese peso lo reparten los otros dos.",
    ],
    limitaciones: [
      "Es crédito devengado, no caja: el Estado reconoce la obligación cuando corresponde pagar, y el giro efectivo a la provincia puede llegar más tarde. Una cuota devengada en diciembre y girada en enero cuenta en diciembre.",
      "Los giros discrecionales se concentran en pocos meses (diciembre suele multiplicar por varios el promedio mensual): la ventana de doce meses absorbe esa estacionalidad, pero un diciembre fuerte o flojo mueve el nivel durante todo el año siguiente.",
      "La base es fija (todo 2023) y envejece con el tiempo, el mismo criterio declarado que usa la conflictividad social. 2023 no fue un año atípico: su nivel real quedó cerca del de 2018 y del de 2022. La historia con la que se fijan los cortes arranca en noviembre de 2017 porque el IPC nacional del INDEC empieza en diciembre de 2016: el devengado existe desde antes, pero no se puede deflactar con el mismo índice.",
      "No distingue a qué provincia fue cada giro ni su color político: mide cuánto, no a quién. Tampoco separa lo que una partida paga por convenio vigente de lo que se decide caso por caso dentro del mismo programa.",
      "La lista de partidas excluidas (coparticipación de la Ciudad de Buenos Aires por fallo, Fondo Nacional de Incentivo Docente, cajas previsionales, hospitales nacionales) es un criterio de CIGOB; otra clasificación de lo automático daría otro nivel. Si el presupuesto crea un programa nuevo con otra descripción, entra salvo que se lo agregue a la lista.",
      "Deja afuera los adelantos financieros del Tesoro, que son un instrumento de negociación importante pero no tienen serie mensual.",
    ],
    faltantes: "Si la consulta falla, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "Presupuesto Abierto puede ajustar el devengado de meses anteriores (registros tardíos, correcciones de imputación). Se recalcula completo desde la fuente en cada actualización, de modo que las revisiones se absorben solas.",
    cambios: [
      { fecha: "2026-11-12", cambio: "Sale del índice político para revisar su formulación, por decisión de la dirección del Monitor. Se sigue calculando y su serie y su escala se conservan. Su 40% de alianzas territoriales pasa a repartirse entre el alineamiento de senadores y la adhesión provincial a las reformas. Con el dato de septiembre de 2026 puntuaba 10, el piso de la escala, así que su salida sube el índice político.", adr: "0426" },
      { fecha: "2026-10-28", cambio: "Pasa de la variación contra los 12 meses previos al nivel real de los últimos 12 meses contra el total real de 2023, como la conflictividad social: la variación interanual leía la base y no el nivel, y después del hundimiento de 2024 una recuperación parcial daba +30%. Los cortes pasan de −50 · −20 · +5 · +30%, puestos mirando el rango de la gestión, a ±36 y ±72%, uno y dos desvíos de la historia de 2017-2023. Con el dato de septiembre de 2026 (−82,1% contra 2023) el componente pasa de 75,8 a 10.", adr: "0397" },
      { fecha: "2026-10-27", cambio: "Entra al índice político en lugar de la medida de transferencias automáticas, con el mismo peso (40% de alianzas territoriales). La reunión del 26 de octubre decidió medir lo que la Nación gira por decisión —ATN y transferencias corrientes y de capital por programa— y no lo que corresponde por coparticipación. La ventana a septiembre de 2026 da +6,0% real (1,25 billones de pesos contra 0,91 de los 12 meses previos, a valores corrientes).", adr: "0378" },
    ],
  },

  eficacia_legislativa: {
    tipo: "indicador",
    id: "eficacia_legislativa",
    cinturon: "politica",
    rezago: "La demora de carga no está garantizada. La fecha de consulta no certifica que el catálogo incluya todos los proyectos o sanciones recientes.",
    fuente: {
      organismo: "Honorable Cámara de Diputados de la Nación (HCDN)",
      operacion: "Datasets «proyectos parlamentarios» y «leyes sancionadas» del portal oficial de datos abiertos",
      serie: "API portal de datos abiertos de datos.hcdn.gob.ar",
      url: "https://datos.hcdn.gob.ar",
      acceso: "Automático: API pública del portal, cruzando los proyectos de ley enviados por el Ejecutivo con el registro oficial de leyes sancionadas (que cubre las sanciones de ambas cámaras).",
    },
    transformaciones: [
      "Identifica los proyectos de ley enviados por el Poder Ejecutivo por su número de expediente — tanto los de la Presidencia como los de la Jefatura de Gabinete, la vía por la que entra siempre el Presupuesto anual — y por su tipo de trámite: las comunicaciones administrativas (avisos de vetos, resoluciones, decisiones administrativas), que llevan numeración similar pero no son proyectos, quedan fuera del denominador.",
      "Toma proyectos con antigüedad de 365 a 730 días, incluyendo ambos límites. El intervalo admite 366 fechas de publicación y no equivale exactamente a doce meses calendario. Cada proyecto tuvo al menos 365 días para tramitarse.",
      "Usa la fecha de publicación parlamentaria, con rectificaciones documentadas del catálogo frente al Trámite Parlamentario original. No la sustituye por la fecha de firma del mensaje. Tarjeta e historia aplican las mismas rectificaciones.",
      "Un proyecto de esa cohorte cuenta como aprobado si figura en el registro oficial de leyes sancionadas, con sanción definitiva fechada hasta el día evaluado, independientemente de la cámara que completó el trámite.",
      "El indicador es aprobados sobre el total de esa cohorte — ya no exige que envío y sanción caigan en la misma ventana.",
    ],
    incidenciaTexto: [
      "El puntaje del índice se asigna por bandas del porcentaje aprobado, interpolado entre los puntos medios de cada banda: más de 50% → el más alto; entre 30% y 50% → alto; entre 15% y 30% → moderado; entre 5% y 15% → bajo; 5% o menos → el más bajo. Las anclas de la interpolación no son los bordes sino los puntos medios: 50% o más → 100; 40% → 85; 22,5% → 65; 10% → 40; 5% o menos → 10 (un 27,3% da 70,5). Los umbrales son una estimación razonada apoyada en tasas históricas de éxito del Ejecutivo. Esas tasas no usan necesariamente la misma cohorte de 365–730 días: no constituyen una calibración estadística comparable. La validación con cohortes equivalentes sigue pendiente.",
      "Integra la dimensión de poder legislativo del índice del cinturón, junto a los vetos insistidos por el Congreso, los decretos derogados por el Congreso y la cobertura de cargos de juez (la razón de decretos de necesidad y urgencia por ley está fuera del índice desde noviembre de 2026). Cuando falta universo en un componente, su peso se redistribuye entre los que puntúan; la tabla de incidencia muestra el peso efectivo del corte.",
    ],
    limitaciones: [
      "Al exigir un año de margen antes de contar un proyecto, el indicador reporta sobre una cohorte de hace 12 a 24 meses, no sobre el año corriente — es menos inmediato a cambio de no castigar a los proyectos recién enviados.",
      "Un trámite que supera los 24 meses nunca llega a contarse dentro de su cohorte: la ventana captura la mediana y el tramo alto de las duraciones observadas, pero los trámites excepcionalmente largos quedan fuera por construcción.",
      "Denominador chico: con pocos proyectos por cohorte (la tarjeta muestra el conteo vigente), uno solo mueve varios puntos porcentuales.",
      "Cuenta proyectos por igual, sin ponderar su peso político. Las iniciativas recientes quedan fuera aunque sean centrales para la agenda actual.",
      "La serie histórica es reproducible: si un proyecto se sanciona después de publicado un punto de la serie, ese punto no se corrige retroactivamente (el indicador vigente puede reflejarlo mientras el proyecto siga dentro de su cohorte).",
    ],
    faltantes: "Si la consulta falla, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "La serie completa se regenera desde la fuente. Las cargas tardías o rectificaciones pueden modificar puntos anteriores; una sanción posterior al corte histórico no cuenta en ese punto.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Mientras el portal de datos abiertos de Diputados no responda, los proyectos del Poder Ejecutivo y su sanción se leen del buscador de proyectos de la Cámara. Ese buscador no separa los mensajes que traen un proyecto de ley de los avisos (comunicaciones de decretos, informes, pedidos de acuerdo), así que los avisos se reconocen por el título. Con esa regla la tarjeta da lo mismo que antes (3 de 11 proyectos, 27,3%) y la serie coincide mes por mes desde enero de 2026; los meses anteriores se conservan como estaban.", adr: "0432" },
      { fecha: "2026-11-16", cambio: "El portal de datos abiertos de Diputados no responde desde el 4 de noviembre de 2026, así que la tarjeta conserva el valor de ese día, marcado como desactualizado. Diputados no sesiona desde el 21 de octubre, así que el valor sigue describiendo la situación. Se tolera hasta 45 días sin actualizar (hasta el 19 de diciembre); pasado ese plazo, la publicación vuelve a frenarse. No cambia el cálculo.", adr: "0431" },
      { fecha: "2026-11-15", cambio: "Pasa de 30% a 55% de poder legislativo: sale por ahora la tarjeta de decretos de necesidad y urgencia por ley (decisión de la dirección del 13 de noviembre) y su peso pasa entero a la eficacia, que queda como la medida de si se gobierna por ley o por decreto. La cobertura de cargos de juez y los vetos insistidos y decretos derogados conservan su peso. En el índice político pasa de 11,6% a 21,3%.", adr: "0429" },
      { fecha: "2026-11-04", cambio: "Sigue siendo el componente que más pesa en poder legislativo (30%), que suma la cobertura de cargos de juez y deja la producción legislativa. Como la dimensión pasa de 22,58% a 38,71% del índice, en el índice político sube de 6,8% a 11,6%.", adr: "0422" },
      { fecha: "2026-09-10", cambio: "Nombre público precisado como eficacia legislativa de proyectos maduros; la ficha muestra conteo y fechas de cohorte. Se explicita la exclusión de agenda reciente y la limitación de comparabilidad de las bandas históricas, sin cambiar umbrales." },
      { fecha: "2026-09-08", cambio: "Se acota también la tarjeta al día de evaluación, igual que la historia. Se explicitan los límites de 365–730 días inclusivos, la demora de catálogo no garantizada y la posibilidad de revisiones por cargas tardías. La cohorte vigente sigue en 2/14 = 14,3%." },
      { fecha: "2026-05", cambio: "Incorporado al cinturón político como medida de la capacidad de convertir la agenda de gobierno en ley." },
      { fecha: "2026-06-30", cambio: "Serie mensual de ventanas móviles de 12 meses desde diciembre de 2023." },
      { fecha: "2026-07-07", cambio: "Pasa a puntuar dentro del índice político (índice paramétrico de cinco dimensiones ponderadas), en la dimensión de poder legislativo — antes el cinturón promediaba en partes iguales las tensiones de sus indicadores." },
      { fecha: "2026-07-11", cambio: "Umbrales de puntaje recalibrados contra la serie mensual real del indicador (32 meses): los anteriores describían la tasa de aprobación de un congreso teórico y dejaban el puntaje en el mínimo casi todos los meses, sin discriminar. Se documenta además que, por construcción de la ventana única de 12 meses, el techo alcanzable del porcentaje es más bajo que una tasa de aprobación de manual." },
      { fecha: "2026-07-15", cambio: "Se reemplazó la ventana compartida entre envío y sanción por una cohorte madura (proyectos con 12-24 meses de margen) — elimina el sesgo hacia abajo que la ventana compartida introducía. Los umbrales de puntaje se recalibraron contra series históricas de otras gestiones en vez de contra el rango de esta." },
      { fecha: "2026-07-15", cambio: "Corrección de fuentes: la aprobación pasa a verificarse contra el registro oficial de leyes sancionadas (que cubre las sanciones definitivas del Senado, antes invisibles), y las comunicaciones administrativas del Ejecutivo dejan de contar como proyectos enviados." },
      { fecha: "2026-07-15", cambio: "Se incorporaron los proyectos enviados por la Jefatura de Gabinete — la vía constitucional del Presupuesto anual, que hasta ahora quedaba fuera del conteo en ambas direcciones (ni el Presupuesto 2025 sin aprobar contaba como fracaso, ni el 2026 aprobado contaría como éxito al madurar su camada)." },
    ],
  },

  cohesion_bloque: {
    tipo: "indicador",
    id: "cohesion_bloque",
    cinturon: "politica",
    rezago: "Los portales de votaciones nominales de las dos cámaras registran cada sesión a los pocos días de ocurrida; el informe recalcula el promedio de los últimos 90 días en cada actualización.",
    fuente: {
      organismo: "Cámara de Diputados y Senado de la Nación",
      operacion: "Votaciones nominales de ambas cámaras — bloque propio de La Libertad Avanza, votaciones divididas (la minoría tuvo al menos 10 % de los votos) de los últimos 90 días en que votó el bloque",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Automático: lectura directa de los portales públicos de votaciones nominales de Diputados y del Senado; sin carga manual del analista.",
    },
    transformaciones: [
      "Para cada acta con al menos un voto a favor o en contra del bloque propio de La Libertad Avanza (se excluyen deliberadamente los bloques aliados de nombre ambiguo, para no inflar la cohesión medida con votos que no son del oficialismo propiamente dicho), calcula qué tan pareja o dispareja fue esa votación puertas adentro: resta los votos a favor menos los votos en contra, toma el valor absoluto y lo divide por el total de votos que emitió el bloque en esa acta.",
      "Por cámara, el cálculo es el promedio de esa cuenta en las votaciones divididas (la minoría tuvo al menos 10 % de los votos) de los últimos 90 días en que votó el bloque. Una votación es dividida cuando el lado que perdió en toda la cámara —el menor entre los votos a favor y los votos en contra— reunió al menos el 10 % de los votos emitidos; las casi unánimes no ponen a prueba la disciplina del bloque y quedan afuera. Abstenciones y ausencias no entran.",
      "En el Senado, el bloque de cada senador es el que tenía el día de la votación. El portal del Senado muestra en todas las actas el bloque actual de cada senador, así que los pases se corrigen con un registro versionado (data/politica/pases_senadores.json, con la fuente de cada pase): por ejemplo, Luis Juez cuenta en La Libertad Avanza recién desde que se incorporó al bloque, y Francisco Paoltroni no cuenta en los meses en que estuvo fuera de él. En Diputados el acta ya trae el bloque del día.",
      "El indicador publicado es el compuesto bicameral: Diputados pesa más que el Senado, con el mismo reparto que las dos cámaras tenían cuando eran indicadores separados (el reparto exacto está en el detalle de la tarjeta). Si una cámara no tiene dato (por ejemplo, receso o ventana sin votaciones divididas), el peso se reparte sobre la que sí lo tiene; la composición por cámara se publica en el detalle de la tarjeta.",
    ],
    anclas: {
      bandas: [
        { banda: "> 99,9", puntaje: 100 },
        { banda: "97 – 99,9", puntaje: 65 },
        { banda: "93,4 – 97", puntaje: 40 },
        { banda: "89,8 – 93,4", puntaje: 10 },
        { banda: "≤ 89,8", puntaje: 10 },
      ],
      puntos: [[89.8, 10], [93.4, 40], [97, 65], [99.9, 100]],
      unidadCorta: "% cohesión",
    },
    incidenciaTexto: [
      "Mide qué tan unido vota el bloque oficialista puertas adentro de las dos cámaras — no si acompaña una «posición oficial», algo que no puede observarse de forma independiente. Si en una votación casi todo el bloque va junto en el mismo sentido (a favor o en contra), la cohesión es alta; si el bloque se parte en partes similares, la cohesión es baja.",
      "Se compara contra la historia: las anclas salen de la cohesión del bloque de Propuesta Republicana (PRO) en el gobierno de Macri (diciembre de 2015 a diciembre de 2018), medida igual —las mismas dos cámaras con el mismo reparto, ventana de 90 días, sólo votaciones divididas—. La media de esa historia da el puntaje intermedio, un desvío por debajo da bajo, dos desvíos por debajo da el más bajo y un desvío por encima (con tope en casi la unanimidad) da el más alto.",
      "Anclas del puntaje, interpoladas en línea recta: 99,9% o más → 100; 97% (la media del PRO 2016-2018) → 65; 93,4% → 40; 89,8% o menos → 10.",
      "Comparte la dimensión de cohesión interna del oficialismo del índice del cinturón a partes iguales con los votos ajenos al aprobar leyes: pesa la mitad de la dimensión. Si falta ese otro indicador, la cohesión lleva la dimensión entera.",
    ],
    limitaciones: [
      "Solo cuenta al bloque propio de La Libertad Avanza: deja afuera a los aliados de bloques separados, una decisión declarada para no inflar la cohesión medida con votos ajenos al oficialismo propiamente dicho.",
      "Las dos cámaras tienen sensibilidad distinta: el bloque de Diputados es grande (un disidente mueve poco el promedio) y el del Senado es chico (un solo voto disidente lo mueve con fuerza). El compuesto pondera esa asimetría (65/35) pero no la elimina — la composición por cámara se publica para poder leerla.",
      "No distingue ausencias de abstenciones: ambas quedan fuera del cálculo igual que si el legislador no hubiera votado.",
      "Depende de que los portales públicos mantengan su estructura actual: un cambio de diseño puede interrumpir la lectura automática hasta que se ajuste.",
      "Las votaciones artículo por artículo de una misma ley cuentan cada una como una votación: una ley muy disputada en particular pesa más que una votada en general sola.",
      "Con el filtro de votaciones divididas quedan menos votaciones en la ventana de 90 días: un solo voto conflictivo mueve el promedio con fuerza, y en un período con sólo votaciones casi unánimes la cámara queda sin dato y el peso pasa a la otra.",
      "La comparación con el PRO de Macri usa, en el Senado de ese período, el bloque que el portal muestra para cada senador en todo su mandato: allí los pases no están corregidos como en el registro del mandato actual. En Diputados la historia sale de los datos abiertos de la Cámara, que traen el bloque de cada votación.",
      "Las actas de Diputados anteriores al 6 de febrero de 2025 ya no están en el portal: su resultado completo (para saber si la votación fue dividida) sale de la copia de cada PDF en el Internet Archive y quedó guardado en el repositorio.",
    ],
    faltantes: "Si la lectura de uno de los portales falla, se conserva el último promedio calculado de esa cámara y el compuesto se arma igual; recién se marca desactualizado si ninguna cámara tuvo una actualización que llegara a su portal en más de 10 días — un receso legislativo sin actas nuevas no cuenta como desactualización.",
    revisiones: "Cuando las fuentes responden, se recalcula el promedio de los últimos 90 días. Ante fallos o receso sin actas se aplica la conservación del último promedio descrita en faltantes. El detalle muestra la fecha de última acta y la condición de caché de cada cámara; la fecha más reciente del compuesto no acredita actualización de ambas.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Desde noviembre de 2026 el sitio de votaciones de la Cámara de Diputados bloquea las consultas. Cuando no entrega un acta, el acta se lee de ArgentinaDatos, un proyecto abierto que replica las mismas actas: son las mismas votaciones, con los mismos totales y encabezados que el documento de la Cámara. Las votaciones ya leídas siguen como estaban; en las nuevas, el conteo por bloque puede diferir en un diputado porque el bloque sale del padrón de ArgentinaDatos. No cambia el cálculo.", adr: "0434" },
      { fecha: "2026-11-01", cambio: "La cohesión del Senado de la tarjeta lee las actas de todos los años que cruza la ventana de 90 días (antes, sólo las del año en curso, así que en enero y febrero la ventana quedaba corta) y se agrega con la misma función que la serie histórica.", adr: "0416" },
      { fecha: "2026-10-28", cambio: "Decisión de Juan: entran sólo las votaciones divididas (la minoría tuvo al menos 10 % de los votos); las casi unánimes empujaban el índice contra 100. Las anclas pasan a la historia previa —media y desvíos del bloque PRO de Macri 2016-2018, medido igual— en lugar de la serie del propio mandato: 99,9 → 100 · 97 → 65 · 93,4 → 40 · 89,8 → 10. La serie histórica se recalcula con el mismo criterio.", adr: "0401" },
      { fecha: "2026-10-28", cambio: "Corrección de datos en el Senado: el bloque de cada senador es el que tenía el día de la votación, desde un registro de pases con fuente. El portal asignaba a cada senador su bloque actual en todas las actas, y se contaba como La Libertad Avanza a Luis Juez y Carmen Álvarez Rivero antes de su pase y a Francisco Paoltroni mientras estuvo expulsado del bloque.", adr: "0400" },
      { fecha: "2026-10-27", cambio: "Pasa a compartir la dimensión de cohesión interna, a partes iguales, con el indicador nuevo de votos ajenos al aprobar leyes: su peso en el índice baja de 16,1% a unos 8%. No cambia el cálculo ni las anclas.", adr: "0376" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Cohesión del bloque oficialista (ambas cámaras)», sin siglas. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "Senado: una descarga fallida o una página sin votos invalida la lectura completa, en la tarjeta y en la reconstrucción anual. La tarjeta excluye actas posteriores al corte; no se publica un promedio parcial como actualización exitosa." },
      { fecha: "2026-09-08", cambio: "El desglose público incorpora fechas de actas y caché por cámara; explica la renormalización al 100% cuando sólo aporta una. Se conserva la fórmula.", adr: "0284" },
      { fecha: "2026-05", cambio: "Incorporado al cinturón como estimación manual, a la espera de una fuente estructurada de votaciones vigente." },
      { fecha: "2026-07-07", cambio: "Deja de ser una estimación manual: pasa a calcularse en forma automática desde las votaciones nominales de Diputados, con una definición observable — qué tan pareja o dispareja es la votación interna del bloque propio, acta por acta." },
      { fecha: "2026-07-09", cambio: "Serie histórica mensual del gráfico y umbrales de puntaje recalibrados contra las series reconstruidas de cada cámara (29 a 31 meses reales)." },
      { fecha: "2026-07-10", cambio: "Revisión editorial del cinturón: las dos cámaras se fusionan en este único indicador bicameral (Diputados 65%, Senado 35% — el reparto que ya tenían como indicadores separados), con umbrales recalibrados contra la serie mensual del compuesto (99,9/99,0/97,0/95,0). La serie del gráfico pasa a ser la del compuesto." },
    ],
  },

  votos_sobre_bancas: {
    tipo: "indicador",
    id: "votos_sobre_bancas",
    cinturon: "politica",
    rezago: "Las actas de votación nominal se publican a los pocos días de la sesión. El indicador promedia las votaciones del último mes que las tuvo: en un mes sin votaciones, como el receso de enero y febrero, la tarjeta conserva el valor de la última y dice de qué mes es.",
    fuente: {
      organismo: "Cámara de Diputados de la Nación",
      operacion: "Actas de votación nominal de Diputados (título, resultado, voto de cada diputado y su bloque), cruzadas con el catálogo de proyectos parlamentarios y los dictámenes de comisión de la Cámara de Diputados para saber quién mandó cada proyecto",
      serie: "Una fila por votación nominal en general de un proyecto de ley del Poder Ejecutivo aprobado con el bloque La Libertad Avanza a favor",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Automático: Diputados, el PDF de cada acta del portal de votaciones; Senado, la página de detalle de cada acta del portal de votaciones. Cada acta se guarda una vez en data/politica/votos_sobre_bancas_actas.json y no se vuelve a descargar.",
    },
    transformaciones: [
      "Se toman las votaciones nominales EN GENERAL de proyectos de ley DEL PODER EJECUTIVO que salieron aprobadas y en las que el bloque La Libertad Avanza (LLA) votó mayoritariamente a favor, es decir, con más votos afirmativos que negativos dentro del bloque. Quedan afuera las leyes cuyo proyecto no mandó el Ejecutivo (capitales nacionales, reconocimientos y otras iniciativas de legisladores, aunque se aprueben por unanimidad), los tratados, convenios, protocolos y acuerdos internacionales (aunque los mande el Ejecutivo, se votan casi por unanimidad y no miden cuánto cuesta aprobar la agenda), las votaciones en particular, las mociones, las habilitaciones sobre tablas, los pedidos de informes, las comisiones investigadoras, los decretos, los pliegos y designaciones, las leyes rechazadas y aquellas en las que LLA votó en contra o empató.",
      "En el Senado el acta declara la etapa (en general, en particular, en general y en particular) y la clave del expediente, y se acepta el sufijo de proyecto de ley. En Diputados el acta no dice qué tipo de proyecto es: se decide por el título de la votación, y una votación única de un Orden del Día cuenta como votación en general.",
      "El origen se resuelve así. En el Senado, el expediente del acta: una clave `PE` o `JGM` es del Ejecutivo; una `CD` (viene de Diputados) se cruza con el catálogo de proyectos parlamentarios, que registra cómo numera cada cámara el mismo proyecto; las claves `S`, `PR`, `PD` o `AC` no cuentan, y un acta sin clave usa la de su Orden del Día. En Diputados el acta no trae expediente: se cruza el número de Orden del Día con el dataset de dictámenes (el más reciente del último año) y los expedientes del dictamen con el catálogo. Una ley del Ejecutivo que pasa por las dos cámaras cuenta en cada una donde se votó en general.",
      "Los tratados se reconocen por el título de la votación: tratado, convención o protocolo, o convenio, acuerdo o enmienda con una contraparte internacional (república, gobierno extranjero, Mercosur, Unión Europea, organismo internacional, doble imposición, libre comercio, extradición…), salvo que sea un convenio interno (provincias, Ciudad de Buenos Aires, Estado Nacional, convenios colectivos). Los acuerdos de agenda económica con acreedores u organismos financieros (conciliación con acreedores, Fondo Monetario Internacional, Banco Interamericano de Desarrollo, Banco Mundial) no se excluyen: cuentan como cualquier otra ley del Ejecutivo.",
      "Para cada votación se cuentan los diputados que votaron a favor, de cualquier bloque. El acta no lista a quien preside la cámara, que no vota salvo empate.",
      "El valor es el promedio simple de las votaciones del mes, contando cada votación una vez. Un mes sin votaciones del universo conserva el valor del último mes que las tuvo.",
      "Sólo cuenta Diputados. En el Senado, aprobar una ley exige un piso de votos ajenos que ya caía en el tramo más alto de la escala anterior, así que no discriminaba.",
      "No cuentan las votaciones anteriores a la instalación del Congreso del 10 de diciembre de 2023: antes, LLA tenía tres bancas en Diputados y no era el bloque oficialista.",
    ],
    anclas: {
      bandas: [
        { banda: "172 o más (dos tercios)", puntaje: 100 },
        { banda: "129,1 – 172", puntaje: 60 },
        { banda: "119 – 129,1", puntaje: 40 },
        { banda: "109 – 119", puntaje: 20 },
        { banda: "menos de 109", puntaje: 10 },
      ],
      puntos: [[99, 10], [109, 20], [119, 40], [129.1, 60], [172, 100]],
      unidadCorta: "diputados a favor",
    },
    incidenciaTexto: [
      "Los cortes de color son los de la revisión de Luis del 3 de noviembre de 2026: más de 129 diputados a favor, la mayoría absoluta de la cámara, es verde; de 119 a 129, amarillo; de 109 a menos de 119, naranja; menos de 109, rojo. Entre anclas el puntaje se interpola en línea recta; el tope de 100 se alcanza con dos tercios de la cámara (172 votos) y el piso de 10, con 99 o menos.",
      "Integra la dimensión de cohesión interna del oficialismo del índice del cinturón, a partes iguales con la cohesión del bloque. Cuando falta el indicador, la dimensión queda en la cohesión.",
    ],
    limitaciones: [
      "Mide cuántos diputados acompañaron, no quién: una ley aprobada con los votos de un bloque grande aliado cuenta igual que una aprobada con muchos bloques chicos. Tampoco distingue a un aliado estable de uno que vota caso por caso.",
      "Mide sólo leyes que se aprobaron: una ley del Ejecutivo que no llega al recinto, o que se rechaza, no baja el valor. Esa derrota la registran otros componentes del índice.",
      "La muestra es chica: alrededor de una votación de ley del Ejecutivo por mes, y un mes con una sola votación toma su valor entero. El acuerdo con acreedores de títulos de deuda, que es una ley de agenda económica, sigue contando.",
      "El origen de las leyes en Diputados depende del dataset de dictámenes, que se carga con rezago: una votación cuyo Orden del Día todavía no figura queda sin origen, no cuenta y se reintenta en cada actualización (a fines de octubre de 2026 eran tres, entre ellas la inviolabilidad de la propiedad privada). El número de Orden del Día se reinicia cada período: se toma el dictamen más reciente del último año con ese número. Las actas sin número de Orden del Día no se pueden cruzar y no cuentan.",
      "El universo de Diputados se decide por el título del acta, que no dice qué clase de proyecto es: una resolución con título de orden del día podría contarse y una ley con un título atípico, quedar afuera. En el Senado, un acta sin clave de expediente se acepta si es un Orden del Día que no es designación ni moción.",
      "El portal de Diputados publica sólo las actas desde el 6 de febrero de 2025 (en la lectura de octubre de 2026 las anteriores devolvían error): la serie arranca ahí. Las actas ya descargadas se conservan en el repositorio.",
      "Depende de que los portales públicos mantengan su estructura: un cambio de diseño interrumpe la lectura hasta que se ajuste el colector.",
    ],
    faltantes: "Si la lectura de alguna acta falla, no se publica un promedio parcial: se conserva el último valor, señalado como desactualizado, y las actas ya leídas no se descargan de nuevo. Sin ningún valor previo, el indicador queda fuera y la dimensión queda con la cohesión del bloque. Un mes sin votaciones no es un faltante: conserva el último valor por regla.",
    revisiones: "Un acta publicada no cambia, así que la serie es reproducible. El criterio de qué título cuenta como ley puede ajustarse: el caché guarda título y conteos de cada acta, y un cambio de criterio recalcula toda la historia sin volver a descargar.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Desde noviembre de 2026 el sitio de votaciones de la Cámara de Diputados bloquea las consultas. Cuando no entrega un acta, el acta se lee de ArgentinaDatos, un proyecto abierto que replica las mismas actas: son las mismas votaciones, con los mismos totales y encabezados que el documento de la Cámara. Las votaciones ya leídas siguen como estaban; en las nuevas, el conteo por bloque puede diferir en un diputado porque el bloque sale del padrón de ArgentinaDatos. No cambia el cálculo.", adr: "0434" },
      { fecha: "2026-11-16", cambio: "Mientras el portal de datos abiertos de Diputados no responda, para saber si una votación es de un proyecto del Poder Ejecutivo se consulta el buscador de proyectos de la Cámara. Con eso se confirmó que la ley de inviolabilidad de la propiedad privada, votada el 21 de octubre de 2026 con 124 votos a favor, es del Ejecutivo, y la tarjeta pasa de 141,5 a 124. Las votaciones del Senado que necesitan la numeración de esa cámara esperan a que el portal vuelva.", adr: "0432" },
      { fecha: "2026-11-16", cambio: "El portal de datos abiertos de Diputados, que identifica qué proyectos mandó el Poder Ejecutivo, no responde desde el 4 de noviembre de 2026, así que la tarjeta conserva el valor de ese día, marcado como desactualizado. Diputados no vota desde el 21 de octubre. Se tolera hasta 45 días sin actualizar (hasta el 19 de diciembre); pasado ese plazo, la publicación vuelve a frenarse. No cambia el cálculo.", adr: "0431" },
      { fecha: "2026-11-04", cambio: "Revisión de Luis del 3 de noviembre: pasa a medir cuántos diputados votaron a favor las leyes del Ejecutivo, promedio de las votaciones del mes, en lugar de los votos ajenos como porcentaje de la cámara promediados en 12 meses. Sale el Senado, donde aprobar una ley ya daba el tramo más alto por construcción. Un mes sin votaciones conserva el puntaje de la última. Cortes: más de 129 verde, de 119 a 129 amarillo, de 109 a menos de 119 naranja y menos de 109 rojo. El universo de votaciones no cambia.", adr: "0423" },
      { fecha: "2026-10-28", cambio: "Corrección de datos en el Senado: las bancas del bloque LLA de cada acta se cuentan con el bloque que cada senador tenía ese día, desde un registro de pases con fuente. El portal asignaba a cada senador su bloque actual en todas las actas, así que Luis Juez y Carmen Álvarez Rivero figuraban en LLA antes de su pase y Francisco Paoltroni mientras estuvo expulsado: las bancas propias quedaban infladas y el excedente, bajo.", adr: "0400" },
      { fecha: "2026-10-27", cambio: "Decisión de Juan: los tratados y convenios internacionales quedan afuera aunque los mande el Ejecutivo: se votan casi por unanimidad y no miden cuánto le cuesta aprobar su agenda. Se reconocen por el título; los acuerdos de agenda económica (acreedores, organismos financieros) se mantienen.", adr: "0376" },
      { fecha: "2026-10-27", cambio: "Decisión de Juan: cuentan sólo las leyes cuyo proyecto mandó el Poder Ejecutivo. Las de origen legislativo (capitales nacionales, reconocimientos) inflaban el valor al techo de la escala. El origen se cruza con el catálogo de proyectos y los dictámenes de Diputados; las anclas y el excedente no cambian.", adr: "0376" },
      { fecha: "2026-10-27", cambio: "Incorporado al cinturón político: votos de otros bloques con que se aprueban las leyes, como % de las bancas de la cámara, Diputados 65% y Senado 35%. Entra a la dimensión de cohesión interna a partes iguales con la cohesión del bloque, que baja a la mitad de la dimensión.", adr: "0376" },
    ],
  },

  alineamiento_senadores_prov: {
    tipo: "indicador",
    id: "alineamiento_senadores_prov",
    cinturon: "politica",
    rezago: "El portal de votaciones nominales del Senado registra cada sesión a los pocos días de ocurrida; el informe recalcula el promedio de los últimos 90 días en cada actualización.",
    fuente: {
      organismo: "Senado de la Nación",
      operacion: "Votaciones nominales del Senado — coincidencia de senadores no alineados con la posición del bloque de La Libertad Avanza, por provincia, actas de los últimos 90 días",
      url: "https://www.senado.gob.ar/votaciones/actas",
      acceso: "Automático: lectura directa del portal público de votaciones nominales del Senado; sin carga manual.",
    },
    transformaciones: [
      "Para cada acta, determina la posición del bloque de La Libertad Avanza (el sentido en el que votó la mayoría de sus senadores). Si el bloque queda empatado, esa acta no aporta señal.",
      "Para cada provincia, mide qué proporción de los votos de sus senadores QUE NO son del bloque de La Libertad Avanza coincidió con esa posición. Las provincias donde los 3 senadores son de La Libertad Avanza quedan fuera del cálculo: su coincidencia sería automática por definición, no aporta información.",
      "El indicador es el promedio simple de esa proporción entre todas las provincias con al menos un senador no-LLA, sobre las actas de los últimos 90 días.",
      "El bloque de cada senador es el que tenía el día de la votación. El portal del Senado muestra en todas las actas el bloque actual de cada senador, así que los pases se corrigen con un registro versionado (data/politica/pases_senadores.json, con la fuente de cada pase): un senador que se sumó a La Libertad Avanza después cuenta como de otro bloque en las votaciones anteriores a su pase, y uno que estuvo fuera del bloque cuenta como de otro bloque en esos meses.",
    ],
    anclas: {
      bandas: [
        { banda: "> 77", puntaje: 100 },
        { banda: "50 – 77", puntaje: 65 },
        { banda: "25 – 50", puntaje: 10 },
        { banda: "≤ 25", puntaje: 10 },
      ],
      puntos: [[25, 10], [50, 65], [77, 100]],
      unidadCorta: "% de coincidencia",
    },
    incidenciaTexto: [
      "Reemplaza, desde julio de 2026, a un indicador de carga manual (\"alineamiento de gobernadores\") que quedó congelado por meses sin una fuente pública estructurada para actualizarlo — dos rondas de búsqueda de fuentes automatizables no encontraron ninguna que midiera directamente la postura del Poder Ejecutivo provincial.",
      "Caveat importante: este indicador mide comportamiento de voto de SENADORES, no la postura pública del gobernador de la provincia — un senador no depende del gobernador de turno, puede responder a la estrategia nacional de su propio partido. Es la mejor señal automatizable disponible hoy, no una medición directa del Poder Ejecutivo provincial.",
      "Se compara contra la historia y contra dos umbrales con significado propio. El ancla superior es la mediana de los tres gobiernos anteriores medidos igual —con los senadores de otros bloques frente al oficialismo de cada uno: Fernández de Kirchner desde 2012, Macri y Alberto Fernández—: llegar a lo que solía acompañar el resto del Senado da el puntaje más alto. Las otras dos son conceptuales: que coincida la mitad de los votos ajenos da un puntaje intermedio, y que coincida un cuarto o menos, el más bajo. El gobierno actual está, en promedio, unos dos desvíos por debajo de esa historia.",
      "Anclas del puntaje, interpoladas en línea recta: 77% o más → 100; 50% → 65; 25% o menos → 10.",
      "Integra la dimensión de alianzas territoriales del índice del cinturón, junto a la adhesión al Régimen de Incentivo para Grandes Inversiones (RIGI); las transferencias no automáticas están fuera del índice desde noviembre de 2026.",
    ],
    limitaciones: [
      "Proxy de comportamiento legislativo, no medición directa de la postura del gobernador (Poder Ejecutivo provincial) — ver caveat arriba.",
      "Incluye votaciones consensuadas (donde todo el Senado vota en el mismo sentido), no solo las genuinamente disputadas — solo se excluyen las actas donde el propio bloque LLA queda internamente empatado.",
      "Bloque LLA chico en el Senado: pocos senadores propios hacen que su 'posición' en un acta dependa de muy pocos votos.",
      "La historia de comparación usa, en los gobiernos anteriores, el bloque que el portal muestra para cada senador en todo su mandato: allí los pases no están corregidos como en el registro del mandato actual.",
      "Depende de que el portal público del Senado mantenga su estructura actual: un cambio de diseño del sitio puede interrumpir la lectura automática hasta que se ajuste.",
    ],
    faltantes: "Si la lectura del sitio falla, se conserva el último promedio calculado; recién se marca desactualizado si pasan más de 10 días sin una actualización que haya llegado al portal — un receso legislativo sin actas nuevas no cuenta como desactualización.",
    revisiones: "Cuando el portal responde y hay actas, se recalcula el promedio de los últimos 90 días. Ante fallos o receso sin actas se conserva el último promedio según la regla de faltantes; esto no es una observación nueva.",
    cambios: [
      { fecha: "2026-11-01", cambio: "La tarjeta lee las actas de todos los años que cruza la ventana de 90 días (antes, sólo las del año en curso, así que en enero y febrero la ventana quedaba corta) y se agrega con la misma función que la serie histórica.", adr: "0416" },
      { fecha: "2026-10-28", cambio: "Decisión de Juan: anclas mixtas contra la historia. 77 → 100 (la mediana de los tres gobiernos anteriores, 2012-2023, medidos igual) · 50 → 65 · 25 → 10, en lugar de los cortes 40/50/60/70 calibrados con la serie del propio mandato, que está unos dos desvíos por debajo de esa historia.", adr: "0402" },
      { fecha: "2026-10-28", cambio: "Corrección de datos: el bloque de cada senador es el que tenía el día de la votación, desde un registro de pases con fuente. El portal asignaba a cada senador su bloque actual en todas las actas, y se tomaba como parte del oficialismo a Luis Juez y Carmen Álvarez Rivero antes de su pase y a Francisco Paoltroni mientras estuvo expulsado del bloque. La serie histórica se recalcula.", adr: "0400" },
      { fecha: "2026-09-08", cambio: "Una descarga fallida o una página sin votos invalida la lectura completa, también en la reconstrucción anual. La tarjeta excluye actas futuras; ante lectura incompleta se aplica la conservación del dato anterior, sin marcar como exitoso un promedio parcial." },
      { fecha: "2026-09-08", cambio: "Se aclara que el recálculo requiere actas y que ante fallos o receso puede conservarse el promedio anterior; se elimina la afirmación incompatible con esa regla.", adr: "0284" },
      { fecha: "2026-07-08", cambio: "Alta como reemplazo de \"alineamiento de gobernadores\" (indicador de carga manual, sin fuente automatizable encontrada): mide coincidencia de voto de senadores no oficialistas con la posición del bloque de gobierno, por provincia." },
      { fecha: "2026-07-09", cambio: "Umbrales de puntaje recalibrados (antes 65/45/25/10, heredados de \"alineamiento de gobernadores\" sin validar) a partir de una serie mensual propia reconstruida (29 meses reales, febrero de 2024 a junio de 2026): nuevos cortes en 70/60/50/40." },
    ],
  },

  adhesion_reformas_provincial: {
    tipo: "indicador",
    id: "adhesion_reformas_provincial",
    cinturon: "politica",
    rezago: "El catálogo nacional puede omitir adhesiones ya publicadas. Se relee la tabla y se verifican leyes complementarias identificadas por la auditoría; el descubrimiento de nuevas omisiones requiere revisión periódica.",
    fuente: {
      organismo: "Ministerio de Agricultura, Ganadería y Pesca (MAGyP) · Boletines Oficiales de Santa Fe y de la Ciudad de Buenos Aires",
      operacion: "Tabla de provincias adheridas al Régimen de Incentivo para Grandes Inversiones (RIGI, Título VII de la Ley 27.742)",
      url: "https://www.magyp.gob.ar/desarrollo-foresto-industrial/provincias-adheridas.php",
      acceso: "Lectura de la tabla MAGyP y verificación del texto de las leyes complementarias: Santa Fe 14.386, artículo 93, y la Ciudad de Buenos Aires 6.949, artículo 1. El registro de complementos es curado y trazable.",
    },
    transformaciones: [
      "Cuenta jurisdicciones únicas de la tabla MAGyP más adhesiones documentadas en leyes complementarias. Al 8 de septiembre de 2026, las omisiones de Santa Fe y CABA elevan el total de 16 a 18 sobre 24 (23 provincias y CABA).",
      "El indicador es ese conteo sobre 24, expresado en porcentaje.",
      "La historia utiliza fechas documentadas: Santa Fe desde el 1 de enero de 2025, vigencia explícita del art. 120 de su ley; CABA desde la publicación del 28 de mayo de 2026. Publicación, sanción y vigencia no son fechas equivalentes; el criterio de cada entrada queda declarado.",
    ],
    anclas: {
      bandas: [
        { banda: "> 80", puntaje: 100 },
        { banda: "60 – 80", puntaje: 85 },
        { banda: "40 – 60", puntaje: 65 },
        { banda: "20 – 40", puntaje: 40 },
        { banda: "≤ 20", puntaje: 10 },
      ],
      puntos: [[20, 10], [30, 40], [50, 65], [70, 85], [80, 100]],
      unidadCorta: "% de jurisdicciones",
    },
    incidenciaTexto: [
      "Mide adhesión a un régimen fiscal y de promoción de inversiones puntual, no el alineamiento político general de una provincia con la Nación — eso lo mide, con otro método, el indicador de alineamiento de senadores por provincia. Una provincia puede adherir al RIGI por conveniencia fiscal aun con un gobernador crítico del gobierno nacional, y a la inversa.",
      "No se superpone con el indicador del RIGI del cinturón de gestión: aquél mide la inversión aprobada sobre la promesa de US$ 100.000 millones, con datos del Ministerio de Economía; éste, cuántas provincias adhirieron por ley. Mismo régimen, otro dato y otra fuente.",
      "El puntaje se interpola entre las anclas del porcentaje de adhesiones. Se conservan las bandas del diseño; corregir el catálogo no modifica sus pesos ni umbrales. La historia reconstruida de un proceso de adhesión todavía abierto no constituye por sí sola una muestra representativa para calibrar anclas permanentes.",
      "Integra la dimensión de alianzas territoriales del índice del cinturón, junto al alineamiento de senadores por provincia; las transferencias no automáticas están fuera del índice desde noviembre de 2026.",
    ],
    limitaciones: [
      "Cuenta la adhesión formal, no la inversión efectiva que esa adhesión termina generando en cada provincia.",
      "El registro describe adhesiones formales acumuladas, no una revisión jurídica exhaustiva de vigencia. No detecta automáticamente derogaciones, restricciones o nuevas omisiones del catálogo; no se afirma que una adhesión sea jurídicamente irreversible.",
      "El sitio fuente tiene una fila vacía mal formada que puede duplicar el nombre de una provincia al leer la tabla; no altera el conteo final porque cada provincia se cuenta una sola vez.",
    ],
    faltantes: "Si falla la tabla o no se puede comprobar una ley complementaria, el colector devuelve ausencia y el proceso conserva la tarjeta anterior como caché, si existe. No publica un descenso calculado con fuentes incompletas.",
    revisiones: "La tabla y los originales complementarios se reconsultan. Las nuevas adhesiones o cambios normativos requieren revisar el catálogo y el registro fechado; una respuesta HTTP 200 no garantiza exhaustividad.",
    cambios: [
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Provincias adheridas al régimen de grandes inversiones»: mide sólo esa adhesión. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "Se incorporan Santa Fe y CABA, omitidas por el catálogo nacional, en tarjeta e historia; se retiran las afirmaciones de actualización inmediata e irreversibilidad jurídica.", adr: "0304" },
      { fecha: "2026-07-07", cambio: "Alta como indicador de la dimensión de alianzas territoriales: mide adhesión fiscal al RIGI, distinta del alineamiento político general que ya capta el indicador de gobernadores." },
      { fecha: "2026-07-09", cambio: "Serie histórica mensual del gráfico: la fecha de adhesión de cada provincia se documentó una por una contra el Boletín Oficial provincial (u otra fuente oficial equivalente)." },
    ],
  },

  gobernadores_alineamiento: {
    tipo: "indicador",
    id: "gobernadores_alineamiento",
    cinturon: "politica",
    rezago: "Se actualiza cuando el analista carga una estimación nueva; a los 45 días el dato se marca como desactualizado.",
    fuente: {
      organismo: "Elaboración CIGOB",
      operacion: "Estimación cualitativa del analista — carga manual declarada",
      acceso: "Carga manual: no existe una fuente pública estructurada del alineamiento político de los 24 gobernadores.",
    },
    transformaciones: [
      "Porcentaje de gobernadores con posición pública de acompañamiento al programa nacional (acuerdos fiscales, apoyo a reformas), evaluado por el analista.",
    ],
    anclas: {
      bandas: [
        { banda: "> 65", puntaje: 100 },
        { banda: "45 – 65", puntaje: 85 },
        { banda: "25 – 45", puntaje: 65 },
        { banda: "10 – 25", puntaje: 40 },
        { banda: "≤ 10", puntaje: 10 },
      ],
      puntos: [[0, 10], [10, 40], [25, 65], [45, 85], [65, 100]],
      unidadCorta: "% alineados",
    },
    incidenciaTexto: [
      "La tensión crece cuando el apoyo se retira, por las bandas de la tabla y no de forma lineal: con 80% de gobernadores alineados la tensión es 0, con 40% es 3,0 y con 0% llega a 9,0 — el tramo más bajo puntúa 10 sobre 100, no cero, porque perder a todos los gobernadores no agota la capacidad de gobierno.",
      "YA NO PUNTÚA. Salió del índice en julio de 2026, reemplazado por el alineamiento de voto de los senadores por provincia: era una estimación manual sin fuente pública estructurada. La escala de arriba y esta lectura describen cómo entraba entonces, cuando el score del cinturón era el promedio simple de las tensiones de sus indicadores; desde julio de 2026 el cinturón puntúa con el índice político, una paramétrica de dimensiones ponderadas.",
    ],
    limitaciones: [
      "Estimación cualitativa no replicable por un lector externo: se publica identificada como tal.",
      "Podría construirse con análisis sistemático de declaraciones en prensa, pero es un proyecto aparte.",
      "El valor entra al promedio del cinturón aunque esté vencido, marcado como desactualizado.",
    ],
    faltantes: "Si no hay valor cargado, el indicador queda fuera y el score del cinturón promedia los presentes.",
    revisiones: "Solo cambia con una nueva carga del analista.",
    cambios: [
      { fecha: "2026-05", cambio: "Incorporado al cinturón como estimación manual: la relación con los gobernadores es una dimensión del capital político sin fuente estructurada." },
      { fecha: "2026-07-08", cambio: "Retirado del peso del índice: reemplazado por alineamiento_senadores_prov, un proxy automatizable de comportamiento de voto legislativo por provincia. Esta ficha queda como referencia histórica." },
    ],
  },

  veto_quorum: {
    tipo: "indicador",
    id: "veto_quorum",
    cinturon: "politica",
    rezago: "Se consulta el índice oficial de sesiones, que puede incluir convocatorias futuras: se excluyen por fecha. El rezago de publicación no está garantizado; se informa la última reunión registrada.",
    fuente: {
      organismo: "Honorable Cámara de Diputados de la Nación (HCDN)",
      operacion: "Índice oficial de sesiones plenarias y versiones taquigráficas",
      serie: "Reuniones identificadas por su enlace individual y fecha",
      url: "https://www.hcdn.gob.ar/sesiones/",
      acceso: "Semiautomático: lectura del índice de reuniones desde 2023, con deduplicación por identidad, exclusión de fechas futuras y selección de la ventana mensual. Quién convocó cada sesión caída se carga a mano con su fuente.",
    },
    transformaciones: [
      "El numerador cuenta las reuniones que el índice oficial clasifica como expresiones en minoría. No se infiere su condición por la duración ni se equipara cualquier sesión no efectuada con falta de quórum.",
      "Una sesión que pidió la oposición y quedó en minoría no cuenta, ni en el numerador ni en el denominador: ahí el oficialismo no fracasó en reunir a la cámara, sino que ganó quedándose afuera. Quién convocó cada sesión caída se toma de un registro cargado a mano con su fuente.",
      "El denominador reúne sesiones legislativas ordinarias, extraordinarias o especiales y reuniones en minoría. Excluye informativas, preparatorias, asambleas, homenajes, presentaciones de presupuesto y citadas no efectuadas. Dos reuniones distintas del mismo día se conservan; dos enlaces de la misma reunión se cuentan una sola vez.",
      "La ventana comprende el mes informado y los once anteriores. Los meses históricos cierran al último día; el mes en curso es parcial hasta el día de consulta. No se reinicia el conteo al cambiar de período legislativo.",
    ],
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice político: mide si la cámara se reúne, no si el Congreso le da vuelta una norma al Ejecutivo. Se sigue calculando y su serie se conserva.",
      "El puntaje del índice se asigna por bandas del porcentaje de sesiones caídas, interpolado entre anclas: 5% o menos → el más alto; entre 5% y 10% → alto; entre 10% y 20% → moderado; entre 20% y 30% → bajo; más de 30% → el más bajo.",
      "Hasta septiembre de 2026 integró la dimensión de poder legislativo del índice del cinturón, junto a la razón de decretos de necesidad y urgencia por ley, la eficacia legislativa, los desafíos legislativos y la producción legislativa. Cuando faltaba universo en un componente, su peso se redistribuye entre los que puntúan; la tabla de incidencia muestra el peso efectivo del corte.",
    ],
    limitaciones: [
      "Las citadas no efectuadas aparecen en el índice pero se excluyen mientras su rótulo no acredite falta de quórum. Tampoco se cuentan negociaciones o convocatorias retiradas sin registro: no es una medida exhaustiva del bloqueo parlamentario.",
      "El denominador es pequeño y cambia con cada reunión; una sola reunión en minoría puede mover varios puntos porcentuales. Deben leerse juntos porcentaje, numerador, denominador y ventana.",
      "La Cámara de Diputados no publica quién convocó cada sesión. El convocante de las sesiones caídas se carga a mano, con la nota de prensa o el documento que lo dice; una sesión caída que todavía no está cargada cuenta como caída del oficialismo hasta que se registre. Las sesiones que sí se realizaron se cuentan todas en el denominador, sin distinguir quién las pidió.",
    ],
    faltantes: "Si la consulta falla, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el indicador queda fuera y los pesos de su dimensión se renormalizan entre los presentes.",
    revisiones: "El índice de sesiones se reconsulta en cada actualización. Las correcciones de fecha, nuevas reuniones publicadas o cambios de clasificación pueden revisar la historia; no se aplica un desplazamiento fijo a los datos del catálogo anterior.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Sale del índice político, junto con las normas desafiadas en el recinto: la revisión del 26 de octubre los consideró mal formulados. Que una sesión caiga por falta de quórum no dice si el Congreso le dio vuelta una norma al Ejecutivo. Lo reemplazan los vetos insistidos y los decretos derogados por las dos cámaras. Se sigue calculando; el índice político no cambia.", adr: "0377" },
      { fecha: "2026-09-08", cambio: "El índice oficial reemplaza al catálogo, cuyas 72 fechas cotejadas estaban desplazadas dos días. Recupera la reunión del 26 de agosto y excluye la convocatoria futura del 9 de septiembre. Se conserva el criterio de minoría y se deduplica por reunión.", adr: "0308" },
      { fecha: "2026-05", cambio: "Incorporado al cinturón político como medida del bloqueo parlamentario." },
      { fecha: "2026-06-30", cambio: "Serie por período legislativo desde 2024." },
      { fecha: "2026-07-07", cambio: "Pasa a puntuar dentro del índice político (índice paramétrico de cinco dimensiones ponderadas), en la dimensión de poder legislativo — antes el cinturón promediaba en partes iguales las tensiones de sus indicadores." },
      { fecha: "2026-07-20", cambio: "Corrección de fondo del criterio de conteo, a partir de una revisión de los registros crudos del dataset oficial. La versión anterior identificaba las sesiones caídas buscando la palabra «fracasada» en el tipo de reunión, lo que dejaba fuera las once sesiones clasificadas «en minoría» —que son el fracaso de quórum propiamente dicho— y en cambio contaba dos sesiones informativas del artículo 71 de la Constitución que no se realizaron, un fenómeno distinto. La ventana pasó además de período legislativo a doce meses móviles, y la serie de anual a mensual." },
      { fecha: "2026-09-24", cambio: "La ficha declara que no se puede separar quién convocó cada sesión (la fuente no lo publica) y qué implica para la lectura; se corrige el peso nominal (15%, tras la salida del bloqueo sostenido el 16 de septiembre de 2026).", adr: "0313,0330" },
      { fecha: "2026-10-15", cambio: "Las sesiones caídas que pidió la oposición dejan de contar: no juntar quórum para una sesión opositora es una victoria del oficialismo, no un Congreso trabado. El convocante se carga a mano con su fuente. Disparó el cambio la sesión del 15 de octubre de 2026 para derogar el decreto de necesidad y urgencia 70/2023, que cayó con 121 de los 129 diputados necesarios.", adr: "0358" },
    ],
  },

  derrotas_legislativas: {
    tipo: "indicador",
    id: "derrotas_legislativas",
    cinturon: "politica",
    rezago: "InfoLeg incorpora decretos y leyes el día de su publicación en el Boletín Oficial; el Senado publica sus actas de votación a los días de cada sesión. Una insistencia se registra con la publicación de la ley en el Boletín Oficial, que llega dos a tres semanas después del voto de la segunda cámara.",
    fuente: {
      organismo: "InfoLeg (Ministerio de Justicia) + Senado de la Nación",
      operacion: "Base de legislación nacional (decretos de observación total o parcial y leyes promulgadas por insistencia) + actas de votación nominal del Senado (tratamientos de decretos bajo la ley 26.122)",
      url: "https://servicios.infoleg.gob.ar/infolegInternet/",
      acceso: "Automático: se buscan los vetos en el buscador oficial de InfoLeg y se filtran las actas del Senado por la fórmula «en los términos de la ley 26.122», contando los votos para clasificar rechazo o aprobación. Cada derrota queda documentada con su fecha, acta y fuente.",
    },
    transformaciones: [
      "Un veto cuenta como derrota cuando ambas cámaras insisten la ley con dos tercios de los votos y la ley se promulga pese al veto (art. 83 de la Constitución); se fecha en el mes en que la insistencia se completa.",
      "Un decreto —de necesidad y urgencia, delegado o de promulgación parcial— cuenta como derrota cuando al menos una cámara lo rechaza en el recinto bajo la ley 26.122; se fecha en el mes del primer rechazo. El rechazo de una sola cámara no deroga el decreto (hace falta el de ambas), pero es una derrota política consumada y así se cuenta.",
      "Cada norma cuenta una sola vez: el segundo rechazo de un decreto (el que consuma la derogación) no suma un evento nuevo.",
      "El indicador es la suma de derrotas de los últimos 12 meses calendario (ventana móvil).",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 1", puntaje: 100 },
        { banda: "1 – 3", puntaje: 85 },
        { banda: "3 – 8", puntaje: 65 },
        { banda: "8 – 14", puntaje: 40 },
        { banda: "> 14", puntaje: 10 },
      ],
      puntos: [[1, 100], [2, 85], [5.5, 65], [11, 40], [14, 10]],
      unidadCorta: "derrotas en 12 meses",
    },
    incidenciaTexto: [
      "Los umbrales se calibraron contra la serie mensual del indicador desde diciembre de 2023: el período va de meses sin ninguna derrota hasta el pico de ocho en doce meses, tras la ola de rechazos e insistencias de agosto-octubre de 2025. Las dos bandas más bajas quedan por encima de todo lo observado: son el margen para escenarios de confrontación más intensos que los ya vistos.",
      "YA NO PUNTÚA. Salió del índice político en julio de 2026, reemplazado en la dimensión de poder legislativo por los desafíos legislativos: el par derrotas/bloqueo correlacionaba −0,984 y se llevaba buena parte de la dimensión para medir una sola cosa. Su valor se sigue relevando y no se convierte en puntaje; la tabla de arriba es la escala con la que puntuaba y se conserva para poder leer la serie histórica.",
    ],
    limitaciones: [
      "Es un indicador de eventos raros con ventana móvil: el valor puede saltar varios enteros de un mes al siguiente, tanto cuando ocurre una tanda de derrotas como —en espejo— doce meses después, cuando esa tanda sale de la ventana. El movimiento de salida es mecánico (aritmética de la ventana), no una mejora política nueva; el detalle de la tarjeta publica la composición del conteo para leerlo con contexto.",
      "Un conteo de cero informa ausencia de derrotas, no necesariamente dominio del Ejecutivo: también puede reflejar que no hubo vetos ni tratamientos de decretos en juego en el período (menos confrontación, no más control).",
      "La detección automática de rechazos de decretos mira las actas del Senado: un rechazo que ocurra primero en Diputados se registra recién cuando el Senado también lo vota (o con una corrección manual del registro). En el período histórico eso habría corrido la fecha de cinco decretos apenas dos semanas, sin alterar el conteo anual.",
      "Las insistencias se fechan por la publicación de la ley en el Boletín Oficial, no por el voto de la segunda cámara: una insistencia votada sobre el fin de mes puede registrarse al mes siguiente. En los tres casos reales del período ambos hechos cayeron en el mismo mes.",
      "Mide derrotas consumadas en el recinto; los amagues que no llegan a votarse (sesiones sin quórum para rechazar un decreto, insistencias que no reúnen los dos tercios) no cuentan — las sesiones fracasadas las captura, con otro método, el indicador de sesiones caídas por quórum.",
    ],
    faltantes: "Si las fuentes fallan, se mantiene el último valor disponible, señalado como desactualizado; el registro de eventos preserva todo el pasado, así que una caída de fuente solo retrasa la detección de eventos nuevos.",
    revisiones: "Los eventos consumados son inmutables (una insistencia no se des-insiste; un rechazo no se des-vota). Los vetos con insistencia incompleta se re-verifican en cada actualización: media insistencia pendiente no caduca y puede completarse en cualquier momento — si eso ocurre, el evento nuevo se fecha en el mes en que se complete, sin reescribir el histórico.",
    cambios: [
      { fecha: "2026-07-09", cambio: "Incorporado al cinturón político: ningún otro indicador capturaba las insistencias de vetos ni los rechazos de decretos en el recinto. Serie mensual completa desde diciembre de 2023." },
    ],
  },

  bloqueo_sostenido: {
    tipo: "indicador",
    id: "bloqueo_sostenido",
    cinturon: "politica",
    rezago: "Las cámaras publican sus actas de votación a los días de cada sesión; el clasificador incorpora las actas nuevas en la actualización nocturna siguiente. La caída de un veto se registra con la publicación de la ley insistida en el Boletín Oficial, dos a tres semanas después del voto de la segunda cámara.",
    fuente: {
      organismo: "Cámara de Diputados + Senado de la Nación + InfoLeg (Ministerio de Justicia)",
      operacion: "Actas de votación nominal de ambas cámaras (insistencias de leyes vetadas y tratamientos de decretos bajo la ley 26.122) + base de legislación nacional (decretos de veto, leyes promulgadas por insistencia)",
      url: "https://votaciones.hcdn.gob.ar",
      acceso: "Semiautomático: se leen las actas de votación de ambas cámaras y se identifica, en cada una, si se trató la insistencia de un veto o el control de un decreto, y cómo salió la votación. Los casos ambiguos quedan en una cola de revisión manual; nunca se infiere el sentido de una votación. El registro de eventos es el mismo que usa el indicador de normas desafiadas en el recinto.",
    },
    transformaciones: [
      "Una norma queda DESAFIADA desde su primera votación en el recinto, gane quien gane: la insistencia de una ley vetada (art. 83 de la Constitución) o el control de un decreto bajo la ley 26.122.",
      "Sigue EN PIE mientras la insistencia no se complete en ambas cámaras (el veto se sostiene con un tercio de una sola) y mientras el decreto no sea rechazado por las dos (el rechazo de una sola cámara no lo deroga, como al decreto de necesidad y urgencia 70/2023).",
      "El indicador es el porcentaje de normas desafiadas en los últimos 12 meses calendario que seguían en pie al cierre del mes: cada punto histórico evalúa el estado a esa fecha, así que una caída posterior no reescribe los meses ya publicados.",
      "Los vetos sin insistencia votada y los decretos que ninguna cámara trató no entran al denominador: sin desafío no hay prueba del bloqueo.",
    ],
    anclas: {
      bandas: [
        { banda: "≥ 90", puntaje: 100 },
        { banda: "75 – 90", puntaje: 85 },
        { banda: "50 – 75", puntaje: 60 },
        { banda: "25 – 50", puntaje: 35 },
        { banda: "< 25", puntaje: 10 },
      ],
      puntos: [[95, 100], [82.5, 85], [62.5, 60], [37.5, 35], [20, 10]],
      unidadCorta: "% en pie",
    },
    incidenciaTexto: [
      "Los cortes 90/75/50/25 son decisiones editoriales sobre una tasa de supervivencia: 100% significa que todas las normas desafiadas siguen en pie. No son umbrales calibrados por una fuente externa ni equivalen a la proporción de bancas necesaria para sostener un veto. El universo combina vetos y decretos, con reglas distintas. La afirmación anterior de que no hubo insistencias entre 2003 y 2025 era incorrecta: el Senado documenta la insistencia completada sobre emergencia en discapacidad el 4 de septiembre de 2025. Ese antecedente no permite inferir una tasa histórica para este universo mixto.",
      "YA NO PUNTÚA. Salió del índice político el 16 de septiembre de 2026: no porque el manejo del denominador vacío estuviera mal —la decisión del 8 de septiembre de 2026 hizo bien en no inventar un cero ni arrastrar la tasa de otra ventana— sino porque un indicador cuya única salida posible en el extremo del fenómeno que mide (doce meses sin ningún desafío, la señal más fuerte de gobernabilidad legislativa que puede dar) es enmudecer, no es una tarjeta. Su valor se sigue relevando y no se convierte en puntaje; la tabla de arriba es la escala con la que puntuaba y se conserva para poder leer la serie histórica. Qué pasó con las normas desafiadas —cuántas hubo y qué proporción sobrevivió— ahora se cuenta en la ficha de «Normas del Ejecutivo desafiadas en el recinto».",
    ],
    limitaciones: [
      "La ventana de 12 meses retiene las caídas durante un año: la recuperación del bloqueo después de una crisis aparece con rezago mecánico, incluso si el Congreso nuevo dejó de desafiar normas (los desafíos viejos salen de la ventana doce meses después, no antes).",
      "Un período sin desafíos votados no genera dato (sin denominador no hay tasa): el indicador queda fuera ese mes y los pesos de su dimensión se renormalizan — ausencia de desafíos puede ser dominio de agenda o simple falta de confrontación, y el indicador no distingue entre ambas.",
      "Con pocos desafíos en ventana la tasa se mueve a saltos grandes (un desafío sobre cuatro son 25 puntos): es un indicador de eventos raros, como las derrotas legislativas.",
      "La moción estándar de la comisión bicameral sobre un decreto es su rechazo; el caso raro de un dictamen de aprobación (una vez en el período: el acuerdo con el Fondo Monetario Internacional) se detecta por el texto del motivo y queda para clasificación manual — la dirección de una moción ambigua nunca se adivina.",
      "Las actas de Diputados se incorporan con la actualización nocturna: un acta publicada hoy se clasifica al día siguiente.",
    ],
    faltantes: "Si las actas o InfoLeg fallan, se mantiene el último resultado disponible, señalado como desactualizado. Si la consulta termina y no hay normas desafiadas en la ventana, se publica «Sin universo»: valor nulo, sin puntaje y con redistribución del peso entre los componentes observados de la dimensión. El conteo de desafíos sí vale cero; no se arrastra una tasa de otra ventana.",
    revisiones: "Las votaciones consumadas son inmutables. Los vetos con media insistencia pendiente se re-verifican en cada actualización (no caducan): si la segunda cámara completa la insistencia, la norma pasa a caída desde ese mes en adelante — los puntos históricos ya publicados no se reescriben, porque cada uno evalúa el estado al cierre de su propio mes.",
    cambios: [
      { fecha: "2026-11-16", cambio: "Desde noviembre de 2026 el sitio de votaciones de la Cámara de Diputados bloquea las consultas. Cuando no entrega un acta, el acta se lee de ArgentinaDatos, un proyecto abierto que replica las mismas actas: son las mismas votaciones, con los mismos totales y encabezados que el documento de la Cámara. No cambia el cálculo.", adr: "0434" },
      { fecha: "2026-09-16", cambio: "Sale del índice político y del tablero. Un indicador que enmudece justo en el extremo del fenómeno que mide —cero desafíos en la ventana, la mejor señal posible— no es una tarjeta; su contenido pasa a la explicación de «Normas del Ejecutivo desafiadas en el recinto».", adr: "0330,0153,0216" },
      { fecha: "2026-09-08", cambio: "Una ventana sin desafíos verificados no define una tasa. Se publica sin universo y fuera del cálculo; una consulta incompleta conserva el dato previo con su fecha.", adr: "0276" },
      { fecha: "2026-07-16", cambio: "Incorporado como la cara ganada del pulso legislativo: los vetos sostenidos y la supervivencia de decretos no puntuaban en ningún indicador (el conteo de derrotas solo registra las normas caídas). Serie mensual desde marzo de 2024." },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // Espíritu de época — un único indicador puntuable (intención migratoria,
  // jul-2026); los tres proxies iniciales (clima electoral, y los icc_utdt/
  // sentimiento_digital compartidos con vida) quedaron como seguimiento
  // interno, fuera del tablero y del score
  // ═══════════════════════════════════════════════════════════════════════

  // ═══════════════════════════════════════════════════════════════════════
  // Gestión — indicadores del ITCG
  // ═══════════════════════════════════════════════════════════════════════
  cepo_mulc: {
    tipo: "indicador",
    id: "cepo_mulc",
    cinturon: "gestion",
    rezago: "Cotizaciones intradiarias: se conservan las marcas de actualización de ambas patas y el corte es el día argentino de la más antigua. La serie mensual usa promedios, y su último punto es el promedio del mes en curso, todavía parcial.",
    fuente: {
      organismo: "dolarapi.com (agregador privado de cotizaciones; el mayorista replica la referencia oficial del dólar mayorista del Banco Central) · para la historia, ArgentinaDatos (del mismo proyecto) y el Banco Central",
      operacion: "Cotizaciones del dólar contado con liquidación y del mayorista; brecha porcentual entre ambos",
      url: "https://dolarapi.com/v1/dolares",
      acceso: "Automático: la tarjeta lee la interfaz pública de dolarapi.com; la serie histórica, desde diciembre de 2023, divide el promedio mensual del contado con liquidación de ArgentinaDatos por el promedio mensual de la referencia oficial del dólar mayorista que publica el Banco Central.",
    },
    transformaciones: [
      "Brecha = (contado con liquidación − mayorista) / mayorista × 100.",
      "Se usa el mayorista y no el minorista de pizarra: el minorista incluye el margen bancario y subestima la brecha.",
      "Tarjeta y serie no usan exactamente los mismos números: la tarjeta toma la última cotización de cada pata en dolarapi.com; cada punto de la serie, los promedios del mes de ArgentinaDatos y del Banco Central.",
      "Una brecha reducida indica más proximidad entre las dos cotizaciones: es una señal de normalización cambiaria, pero no permite establecer por sí sola que hayan desaparecido todas las restricciones de acceso al mercado de cambios.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 5", puntaje: 100 },
        { banda: "5 – 10", puntaje: 85 },
        { banda: "10 – 15", puntaje: 65 },
        { banda: "15 – 25", puntaje: 40 },
        { banda: "> 25", puntaje: 10 },
      ],
      puntos: [[5, 100], [7.5, 85], [12.5, 65], [20, 40], [25, 10]],
      unidadCorta: "%",
    },
    limitaciones: [
      "La fuente de la tarjeta es un agregador privado, no un organismo oficial. Se contrastó con el cierre del 26 de octubre de 2026: el contado con liquidación daba 1.682,50 en dolarapi.com y 1.682,65 en Ámbito, y el mayorista 1.541 en los dos y en la referencia oficial del Banco Central; la brecha del 26 de octubre de 2026 era la misma con cualquiera de las fuentes (9,2 %). Es un contraste de ese día, no el dato vigente, que muestra la tarjeta.",
      "Mide las restricciones cambiarias por su precio —cuánto más paga quien compra dólares por fuera del mercado oficial de cambios; desde que en abril de 2025 se levantaron las restricciones para las personas, sobre todo empresas que giran utilidades o mueven capitales—, no el conjunto de restricciones normativas: la brecha puede ser baja con restricciones vigentes y moverse por tasas o por elecciones sin que cambie ninguna norma.",
      "La tarjeta usa las últimas cotizaciones disponibles del contado con liquidación y del mayorista, que pueden ser de horas distintas; la serie usa promedios mensuales. La diferencia puede ser material y no representa una incoherencia aritmética.",
      "Las bandas salen del documento metodológico del índice de gestión de julio de 2026 («brecha sostenida por debajo de 10-15 % = condiciones óptimas de unificación»), no de una calibración contra la historia.",
    ],
    faltantes: "Si la API falla, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "Cotizaciones intradiarias que pueden actualizarse; el punto del mes corriente se recalcula a diario.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La ficha se revisa contra el cálculo: declara la fuente de la serie histórica (ArgentinaDatos y el Banco Central) y que tarjeta y serie no usan los mismos números, fecha el contraste de fuentes como un dato del 26 de octubre y saca las siglas. No cambia el cálculo." },
      { fecha: "2026-10-27", cambio: "Se contrastan las cotizaciones con otra fuente (Ámbito y la referencia oficial del dólar mayorista del Banco Central): coinciden. No cambia el cálculo." },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Brecha cambiaria», sin «cepo»: mide un precio, no el desarme de las restricciones. La descripción declara que las cotizaciones salen de un servicio privado (dolarapi.com). No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-05", cambio: "Versión inicial del indicador sobre la brecha entre el contado con liquidación y el oficial minorista, en la escala de avance del cinturón anterior." },
      { fecha: "2026-09-08", cambio: "La fecha proviene de la cotización más antigua, no del día de consulta. Se conservan precios y marcas de tiempo; fechas ausentes o inválidas y precios no positivos o no finitos provocan fallback al cache existente.", adr: "0280" },
      { fecha: "2026-07-02", cambio: "Entra al índice de gestión con umbrales institucionales sobre la brecha entre el contado con liquidación y el mayorista." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas. Además, la brecha deja de puntuar una segunda vez dentro del compuesto de apertura comercial: puntúa una sola vez, acá." },
      { fecha: "2026-10-24", cambio: "La explicación de la tarjeta deja de decir que una brecha cerca de cero significa que «el cepo dejó de morder»: es una señal de normalización cambiaria, no prueba que hayan desaparecido todas las restricciones. No cambia el cálculo.", adr: "0361" },
    ],
  },

  apertura_comercial: {
    tipo: "indicador",
    id: "apertura_comercial",
    cinturon: "gestion",
    rezago: "El titular usa el último mes común entre cinco series oficiales con rezagos distintos: unos 2 meses.",
    fuente: {
      organismo: "Agencia de Recaudación y Control Aduanero (ARCA: recaudación de derechos) + Instituto Nacional de Estadística y Censos (INDEC: intercambio comercial) + Banco Central de la República Argentina (BCRA: tipo de cambio)",
      operacion: "Alícuota efectiva del comercio exterior: derechos de exportación, importación y tasa de estadística recaudados sobre el intercambio total",
      serie: "142.3_DEREC_2001_M_20 y _26 (derechos) · 74.3_IET_0_M_16 y 74.3_IIT_0_M_25 (ICA) · API BCRA (A3500 promedio)",
      url: "https://www.afip.gob.ar/institucional/estudios/",
      acceso: "Automático: APIs públicas de series de tiempo y del BCRA, con el cuadro mensual de recaudación de Economía para el último mes; el ICA se completa con la planilla original descubierta en el catálogo INDEC.",
    },
    transformaciones: [
      "Alícuota = derechos de exportación + importación y tasa de estadística (convertidos a dólares por el tipo de cambio oficial promedio del mes) sobre el intercambio total (exportaciones + importaciones). La serie de importación incluye la tasa de estadística.",
      "Lectura llana: cuántos centavos recauda este conjunto de gravámenes por cada dólar comerciado. Las bandas son anclas del monitor: una recaudación baja no demuestra ausencia de restricciones y una alta no demuestra cierre del comercio.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ 1", puntaje: 100 },
        { banda: "1 – 3,5", puntaje: 85 },
        { banda: "3,5 – 7", puntaje: 65 },
        { banda: "7 – 11", puntaje: 40 },
        { banda: "> 11", puntaje: 10 },
      ],
      puntos: [[1, 100], [2.25, 85], [5.25, 65], [9, 40], [11, 10]],
      unidadCorta: "%",
    },
    limitaciones: [
      "Mide recaudación relativa al intercambio, no las alícuotas legales ni las barreras no arancelarias. También cambia por composición del comercio y momentos de pago.",
      "El «canal verde» aduanero (parte del diseño institucional original) sigue sin fuente pública estructurada y no se mide.",
      "Depende del mes común entre cinco series con rezagos distintos.",
    ],
    faltantes: "Si falta un insumo, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "Las series oficiales pueden revisarse; la serie propia se recalcula completa en cada actualización.",
    cambios: [
      { fecha: "2027-01-02", cambio: "La recaudación del último mes sale del cuadro que Economía publica el primer día hábil del mes siguiente; la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. En los meses que tienen las dos fuentes los números coinciden. Con eso los derechos de exportación e importación de noviembre de 2026 dejan de demorar al indicador.", adr: "0461" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Impuestos sobre el comercio exterior», que es lo que mide: la recaudación aduanera por dólar de intercambio. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-09-08", cambio: "Tarjeta e historia comparten el ICA original vigente y el mismo cálculo; se explicita la tasa de estadística incluida en la serie de importación y el alcance de las anclas.", adr: "0282" },
      { fecha: "2026-05", cambio: "Versión inicial como variación interanual de importaciones (aproximación de apertura)." },
      { fecha: "2026-07-02", cambio: "Pasa a un compuesto de liberalización (brecha cambiaria + alícuota) con el índice de gestión." },
      { fecha: "2026-07-03", cambio: "Queda la alícuota efectiva sola: la brecha cambiaria ya puntuaba como indicador propio y el compuesto la hacía pesar dos veces en la dimensión. Las anclas se eligieron sobre la recta del documento (0% → 100 · 15% → 0)." },
    ],
  },

  desregulacion_normativa: {
    tipo: "indicador",
    id: "desregulacion_normativa",
    cinturon: "gestion",
    rezago: "El ministerio publica el informe de cada mes durante las primeras semanas del siguiente (alrededor de 1 mes).",
    fuente: {
      organismo: "Ministerio de Desregulación y Transformación del Estado — Unidad de Evaluación de Impacto",
      operacion: "Análisis de la desregulación implementada, informe mensual — artículos de normas modificados o eliminados, acumulados desde el 10 de diciembre de 2023",
      url: "https://www.argentina.gob.ar/desregulacion/desregulacion-en-numeros",
      acceso: "Automático: se leen los enlaces de la página oficial y se extraen las cifras de portada y las etiquetas del gráfico de los últimos tres meses. Los nombres de archivo son irregulares, por lo que se descubren en el portal. Se conserva cada edición con URL y huella del PDF cuando se vuelve a consultar; la última edición se consulta nuevamente para detectar revisiones.",
    },
    transformaciones: [
      "El informe publica tres cifras: cuántas normas de desregulación se dictaron, cuántas normas anteriores alcanzaron y cuántos artículos quedaron modificados o eliminados. El indicador usa la tercera; las otras dos se muestran en la tarjeta como contexto.",
      "Se eligió el recuento de artículos porque las normas no son equivalentes entre sí: un decreto que reescribe quinientos artículos y una resolución que toca uno cuentan igual si se cuentan normas, y muy distinto si se cuentan artículos. Es la misma objeción que señaló la revisión externa del cinturón.",
      "El valor del mes es la cifra que el propio informe publica. Las etiquetas de los últimos tres meses de la edición más reciente prevalecen sobre los titulares anteriores. El aumento mensual se calcula entre dos acumulados de esa serie revisada: agosto de 2026 publica 17.115 y revisa julio a 16.848, por lo que el incremento es 267, no 344.",
      "El período se toma de la fecha de corte del informe («al 31 de octubre de 2025»), no del mes de su tapa: hay informes cuya portada dice un mes y cuyo corte cae en el siguiente.",
      "Como complemento, la tarjeta muestra cuántas normas de desregulación corresponden a cada sector, según la clasificación que publica el propio informe (once sectores, de Agroindustria a Sector Inmobiliario). El desglose se publica sólo si los sectores suman el total de normas del mismo informe. No puntúa: el valor sigue siendo el recuento de artículos. El ministerio no publica clasificación por tipo de norma ni por naturaleza del cambio.",
      "La serie histórica hasta abril de 2026 se reconstruyó midiendo las barras del gráfico de artículos acumulados que publica el informe, porque ese gráfico es la única fuente oficial con detalle mes a mes desde diciembre de 2023. La medición se calibró con la cifra del mismo informe y se contrastó contra los otros nueve informes, que son independientes de ese gráfico.",
    ],
    anclas: {
      bandas: [
        { banda: "> 30.000", puntaje: 100 },
        { banda: "15.000 – 30.000", puntaje: 85 },
        { banda: "7.000 – 15.000", puntaje: 60 },
        { banda: "2.500 – 7.000", puntaje: 35 },
        { banda: "≤ 2.500", puntaje: 10 },
      ],
      puntos: [[2500, 10], [4750, 35], [11000, 60], [22500, 85], [30000, 100]],
      unidadCorta: "artículos",
    },
    limitaciones: [
      "Es el Gobierno midiendo su propio programa. El organismo que publica el recuento —el Ministerio de Desregulación y Transformación del Estado— es el mismo que conduce el programa que el recuento mide: es el ejecutor informando su propia ejecución. Eso no lo invalida, porque es el registro primario y el único con detalle mes a mes, pero fija el criterio de qué norma cuenta como «de desregulación» y por lo tanto qué artículos se computan. Ningún tercero audita ese recuento. Es la contrapartida de usar la cifra oficial en lugar de una reconstrucción propia.",
      "Cuenta actos, no efectos. El indicador registra que un artículo fue modificado o eliminado por una norma; no registra si esa norma llegó a regir. Un artículo derogado que después la Justicia suspende suma exactamente igual que uno que se aplica, y una derogación que otra norma posterior revierte queda contada las dos veces que se la dictó. La distancia entre firmar la desregulación y que la desregulación ocurra no está medida acá.",
      "Existe una medición independiente de esa distancia, y es la razón por la que la limitación anterior no es hipotética. Chequeado y elDiarioAR clasificaron 161 medidas dictadas entre el 10 de diciembre de 2023 y el 31 de mayo de 2025 según su impacto real, con criterio publicado —cuatro niveles según grado de implementación y magnitud del cambio—, consulta a unos treinta especialistas y más de veinte pedidos de acceso a la información. El resultado, difundido el 19 de diciembre de 2025 en el marco del Data Journalism Visualization Bootcamp del Foro de Periodismo Argentino (FOPEA) y navegable en impactosdesregularizacion.fopea.org: 38,5% de impacto moderado, 26,7% alto, 22,4% bajo y 12,4% nulo, donde nulo significa que la Justicia suspendió sus efectos o que otra norma posterior la derogó. Alrededor de una de cada ocho medidas relevadas no llegó a regir.",
      "En esa misma base, el instrumento con que se desregula predice la supervivencia de la medida mucho más que su contenido: las 45 medidas atribuidas al decreto de necesidad y urgencia 70/2023 tienen 35,6% de impacto nulo y las 116 dictadas después, 3,4% — dieciséis de los veinte casos nulos provienen del decreto fundacional. La brecha conviene leerla con cuidado y no como dieciséis frenos independientes: doce de esos dieciséis son el capítulo laboral de ese mismo decreto, un único bloqueo judicial que la base registra como doce medidas distintas.",
      "Esa base es un corte único y no un seguimiento vivo: se publicó una sola vez, cubre hasta mayo de 2025 y no se actualiza. Por eso el proyecto la cita como anotación de lectura y no la usa como componente del índice ni como validación externa recurrente. Su clasificación de impacto es cualitativa y la fijaron sus autores; tampoco audita el recuento oficial de artículos, porque mide otra cosa: una cuenta medidas y su efecto, la otra cuenta articulado alcanzado.",
      "Las cifras citadas de esa base se recalcularon sobre su planilla original y no sobre el resumen periodístico, y dos detalles justifican la advertencia. El 28% de impacto alto que difundieron las notas es el residuo de redondear los otros tres niveles hacia abajo: sobre las 161 filas la proporción es 26,7%. Y la planilla arrastra once filas del decreto de necesidad y urgencia 70/2023 fechadas en diciembre de 2024 en vez de diciembre de 2023, de modo que su distribución mensual no se puede leer sin corregirla — hecha la corrección, diciembre de 2023 pasa de 36 a 47 medidas y diciembre de 2024 de 27 a 17. El total de 161 y el reparto por impacto no dependen de esa corrección.",
      "La escala de referencia es una convención del proyecto. El ministerio publica el recuento pero no declara ninguna meta, así que el punto en que la desregulación se considera completa lo fijamos nosotros. Conviene leer el indicador por su evolución más que por su nivel absoluto. Se evaluó reemplazar esa convención por una división contra el stock de normas vigentes, y se descartó: el recuento del ministerio incluye resoluciones, mientras que el stock disponible de normas nacionales vigentes de alcance general está compuesto sólo por leyes y decretos, de modo que los dos universos no son comparables.",
      "Contar artículos corrige la equivalencia entre normas de peso muy distinto, pero no la resuelve del todo: un artículo que libera un mercado entero sigue contando igual que uno que ajusta una definición.",
      "El ministerio revisa su serie hacia atrás, y lo ha hecho de forma sustantiva. El informe publica la versión corregida y es la que se usa, del mismo modo que se usa la última revisión de una serie estadística.",
      "La serie anterior a abril de 2026 proviene de la medición de un gráfico y no de cifras publicadas como texto. El contraste contra los nueve informes que publican su total arroja coincidencia exacta en cinco casos y una diferencia máxima de cuarenta y cinco artículos sobre una serie que supera los dieciséis mil, es decir alrededor de tres décimas de punto porcentual.",
    ],
    faltantes: "Si el informe del mes todavía no salió o el PDF no se puede leer, se mantiene el último valor disponible, señalado como desactualizado; sin ningún valor previo, el peso se redistribuye entre los otros indicadores de la dimensión.",
    revisiones: "El ministerio revisa su serie hacia atrás. El informe conserva cada publicación y toma siempre la última cifra oficial de cada mes.",
    cambios: [
      { fecha: "2026-10-28", cambio: "La tabla de colores separa el rojo (menos de 3.400 artículos) del naranja, que se mostraban fusionados por un error del motor. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-05", cambio: "Automatizado desde el inicio del cinturón con la misma búsqueda, en escala lineal." },
      { fecha: "2026-07-02", cambio: "Umbrales institucionales del índice de gestión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-07-20", cambio: "Cambio de unidad, a partir de una revisión externa del cinturón. El indicador contaba las normas cuyo texto mencionaba una derogación en cualquier parte del documento, y cerca de la mitad de lo contado no derogaba nada: eran normas que en sus considerandos referían la derogación hecha por otra. Ahora se lee la parte dispositiva y se cuentan las normas efectivamente derogadas. Se corrigió además una afirmación equivocada de esta misma ficha, que sostenía que el decreto de necesidad y urgencia de diciembre de 2023 no figuraba en la fuente: sí figura, y siempre estuvo contado, aunque pesaba como una sola norma pese a derogar treinta y ocho." },
      { fecha: "2026-07-25", cambio: "Cambio de fuente, a propuesta de la revisión externa del cinturón. El indicador dejó de construirse con un conteo propio sobre la base de legislación y pasó a publicar la cifra oficial del Ministerio de Desregulación y Transformación del Estado, que es el organismo que conduce el programa. La serie histórica se reconstruyó completa desde diciembre de 2023. El puntaje se movió de setenta y dos a setenta y tres: cambió de dónde sale el número, no el resultado." },
      { fecha: "2026-08-21", cambio: "Se amplió lo que la ficha declara sobre sí misma, sin tocar el indicador, su peso ni su cálculo. Quedó dicho que el recuento mide actos y no efectos —un artículo derogado que la Justicia suspende suma igual que uno que rige— y que quien lo publica es el ministerio que ejecuta el programa que el recuento mide. Se sumó como contraste la investigación de Chequeado y elDiarioAR difundida en diciembre de 2025, que clasificó por impacto real las medidas dictadas hasta mayo de 2025; sus cifras se recalcularon sobre la planilla original de la investigación y no sobre su resumen periodístico. Esa base se cita como anotación de lectura: es un corte único y no un seguimiento vivo, así que no puede ser componente del índice ni validación externa recurrente." },
      { fecha: "2026-08-29", cambio: "El valor de respaldo seguía en 57 «% de avance desregulatorio», la unidad anterior al cambio del 26 de julio de 2026, que pasó la escala de normas a artículos. Contra la banda de hoy esos 57 se leían como 57 artículos. Se corrigió a 16.771 artículos, la última lectura verificada del informe ministerial, y el respaldo dejó de tener prioridad sobre el último valor en vivo.", adr: "0269,0143" },
      { fecha: "2026-09-08", cambio: "Se incorporan las revisiones impresas en el gráfico de los últimos tres meses. Agosto revisa julio a 16.848 artículos; con agosto en 17.115, la variación es 267. Se corrigen tarjeta e historia, conservando la procedencia de las ediciones.", adr: "0292" },
      { fecha: "2026-10-24", cambio: "El rótulo aclara que mide volumen de intervención normativa, no la importancia ni la efectividad de cada cambio. No cambia el cálculo.", adr: "0361" },
      { fecha: "2026-10-26", cambio: "Se agrega, como complemento que no puntúa, la cantidad de normas de desregulación por sector que publica el informe del ministerio (agosto de 2026: 770 normas en once sectores, encabezados por Agroindustria con 125). Responde a la auditoría externa, que pedía distinguir el alcance de cada cambio. No cambia el valor.", adr: "0363" },
    ],
  },

  reduccion_estado: {
    tipo: "indicador",
    id: "reduccion_estado",
    cinturon: "gestion",
    rezago: "La serie de dotación se publica con unos 2 meses de rezago; los últimos meses aparecen imputados y se revisan.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC) + Secretaría de Transformación del Estado",
      operacion: "Dotación de personal del Estado nacional (serie mensual). La planilla abre el total en dos universos: la Administración Pública Nacional y las empresas y sociedades del Estado; este indicador usa el primero",
      serie: "Planilla oficial serie_dotacion_apn.xlsx, cuadro 1, fila «Administración pública nacional» — que agrupa la administración centralizada, la descentralizada, la desconcentrada y otros entes, y NO incluye las empresas del Estado",
      url: "https://www.indec.gob.ar/indec/web/Institucional-Indec-empleoAPN",
      acceso: "Automático: lectura de la planilla oficial.",
    },
    transformaciones: [
      "Variación porcentual de la dotación contra la línea de base de diciembre de 2023 (231.305 agentes).",
      "A diferencia de las series previsionales, excluye provincias y municipios: es la métrica insignia de la reforma del Estado nacional.",
      "También excluye a las empresas y sociedades del Estado, que la planilla informa por separado. Se eligió la Administración Pública Nacional porque es el universo sobre el que el Poder Ejecutivo decide directamente su planta. La elección no cambia la lectura: la caída de la Administración Pública Nacional, la de las empresas del Estado y la del universo completo son parecidas; las cifras vigentes de cada una están en el dato publicado.",
      "Sí incluye a las fuerzas armadas y de seguridad. Siete entidades informan su dotación dentro de la Administración Pública Nacional: los estados mayores del Ejército, la Armada, la Fuerza Aérea y el Estado Mayor Conjunto, más Gendarmería, Prefectura y la Policía de Seguridad Aeroportuaria. Representan alrededor del diez por ciento del total y se redujeron menos que el resto, de modo que su presencia atenúa levemente el ajuste medido: a febrero de 2026 el conjunto cae 18,6% y la planta civil sola 19,0%. No se las descuenta —son parte del Estado y sostener sus dotaciones también es una decisión de gobierno—, pero el desglose se publica en la tarjeta para que cada lector pueda hacer la cuenta que prefiera.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −25,7", puntaje: 100 },
        { banda: "−25,7 – −17,1", puntaje: 85 },
        { banda: "−17,1 – −8,6", puntaje: 65 },
        { banda: "−8,6 – 0", puntaje: 40 },
        { banda: "> 0", puntaje: 10 },
      ],
      puntos: [[-25.7, 100], [-21.4, 85], [-12.85, 65], [-4.3, 40], [0, 10]],
      unidadCorta: "% frente a diciembre de 2023",
    },
    dobleUso: "Mide personas; el costo de la nómina lo mide por separado el gasto de funcionamiento — dos patas complementarias declaradas de la misma dimensión. La masa salarial las acompañó hasta agosto de 2026, cuando salió del índice de gestión.",
    limitaciones: [
      "Los meses recientes vienen imputados y el INDEC los revisa hacia atrás.",
      "El 100 corresponde a recortar otro 10% de la planta durante 2026 sobre el nivel de diciembre de 2025: −25,7% contra diciembre de 2023. Esa meta la informó la prensa citando fuentes oficiales (Clarín, vía Cadena 3); el Gobierno no publicó un número y evitó confirmarlo. Es la única referencia externa encontrada: ni el Presupuesto 2026 ni el acuerdo con el Fondo Monetario Internacional fijan una meta de planta. Los cortes intermedios conservan la forma de la escala anterior.",
      "Mide personas, no costo. La reducción de la planta puede convivir con un gasto salarial que no baje en la misma proporción, y por eso el cinturón sigue ambas cosas por separado.",
      "La baja no sale de cambios en lo que cuenta la serie. Revisadas las aclaraciones de la planilla del INDEC (octubre de 2026): los organismos que dejan de informar por separado se fusionan o se traspasan dentro de la administración nacional, y su personal se sigue contando; los que se disolvieron (Instituto Nacional contra la Discriminación, la Xenofobia y el Racismo; Instituto Nacional de la Juventud; Ente Nacional de Obras Hídricas de Saneamiento) son recorte real. La única entidad que salió del conteo sin fusión fue una empresa en liquidación con un empleado, fuera de este universo. Los organismos que no informan un mes llevan su último dato (imputación del INDEC).",
    ],
    faltantes: "Con la planilla caída, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "La fuente revisa los meses imputados en cada publicación; la serie propia se relee completa en cada actualización.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Se verifica que la baja no sea un efecto de cambios en el universo de la serie (fusiones, traspasos, disoluciones): no lo es, y la ficha lo explica. No cambia el cálculo." },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Empleados de la administración nacional» y la unidad dice la base: «% frente a diciembre de 2023». No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-05", cambio: "Versión inicial sobre la serie previsional trimestral, con meta de largo plazo." },
      { fecha: "2026-07-02", cambio: "Pasa a la planilla mensual de dotación de la Administración Pública Nacional contra diciembre de 2023, con umbrales del índice de gestión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-10-24", cambio: "La dimensión Reforma del Estado aclara que su puntaje máximo refleja las referencias de dotación y gasto de funcionamiento, no una reforma del Estado completada. No cambia el cálculo.", adr: "0361" },
      { fecha: "2026-10-26", cambio: "La escala deja de calibrarse con el recorte observado. El 100 pasa de −12% a −25,7%: la meta de recortar otro 10% de la planta en 2026 que informó la prensa citando fuentes oficiales. Con −21,4% el puntaje baja de 100 a 85 y la dimensión, de 100 a cerca de 91. Responde a la auditoría externa, que objetaba que el 100 se leyera como reforma completa.", adr: "0364" },
    ],
  },

  gasto_funcionamiento: {
    tipo: "indicador",
    id: "gasto_funcionamiento",
    cinturon: "gestion",
    rezago: "Unas dos semanas y media: Economía publica el mes entre el 16 y el 18 del mes siguiente.",
    fuente: {
      organismo: "Secretaría de Hacienda; deflactor: Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Gastos de funcionamiento del Estado nacional (salarios + otros gastos), variación real del promedio de los últimos 12 meses contra el promedio de los 12 meses de 2023",
      serie: "452.2_SALARIOSIOS_0_T_8_22 + 452.2_OTROS_GASTNTO_0_T_27_55 + índice de precios al consumidor (IPC) 148.3_INIVELNAL_DICI_M_26 · API de datos.gob.ar, con el último mes de la planilla del informe mensual de ingresos y gastos",
      url: "https://www.argentina.gob.ar/economia/sechacienda/infoestadistica",
      acceso: "Automático: planilla mensual de Economía para el último mes y API pública de series de tiempo para la historia.",
    },
    transformaciones: [
      "Total = salarios + otros gastos de funcionamiento, base caja de la serie mensual de gastos de funcionamiento.",
      "Cada mes se deflacta con el índice de precios al consumidor (IPC) y se promedian los últimos 12 meses y los doce de 2023 (enero a diciembre); la variación real es el cociente de los dos promedios. Los dos lados traen los dos medios aguinaldos (junio y diciembre), así que el efecto del aguinaldo se cancela.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −25", puntaje: 100 },
        { banda: "−25 – −15", puntaje: 85 },
        { banda: "−15 – −5", puntaje: 65 },
        { banda: "−5 – 0", puntaje: 40 },
        { banda: "> 0", puntaje: 10 },
      ],
      puntos: [[-25, 100], [-20, 85], [-10, 65], [-2.5, 40], [0, 10]],
      unidadCorta: "% real frente al promedio de 2023",
    },
    dobleUso: "Su componente de salarios se solapa conceptualmente con la masa salarial (fuente distinta), que el marco trataba como pata complementaria hasta que salió del índice de gestión, en agosto de 2026. Desde entonces es la única lectura del costo de la nómina dentro de la dimensión, y acompaña a la dotación de personal, que mide cuánta gente hay y no cuánto cuesta.",
    limitaciones: [
      "Bandas calibradas a mano contra el ajuste 2024, un episodio históricamente atípico.",
      "Incluye los sueldos: es la suma de salarios y otros gastos de funcionamiento. La masa salarial salió del índice en agosto de 2026, así que el costo de la nómina se lee sólo acá; la cantidad de personas, en la dotación.",
      "Compara el promedio de los últimos doce meses con el promedio de los doce meses de 2023, todo el año anterior al mandato, y no con el último trimestre de 2023 como el resto del Monitor. La razón es el aguinaldo: el gasto es un flujo con medio aguinaldo en junio y otro en diciembre, así que un mes suelto o tres meses salteados saltan según caiga o no uno, y doce meses contra octubre–diciembre exageran la caída porque la base trae uno solo en tres meses. Con doce meses de cada lado los dos traen los dos medios aguinaldos y el efecto se cancela. Como promedia un año entero, reacciona más lento que un mes suelto a un cambio reciente. La base es anterior al mandato.",
      "La fuente es base caja y revisable. No corresponde al devengado de Presupuesto Abierto: cambian el momento de registro y el universo institucional.",
    ],
    faltantes: "Si falta un insumo, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "Series revisables por el publicador; la serie propia se recalcula entera en cada actualización.",
    cambios: [
      { fecha: "2026-11-27", cambio: "El último mes sale de la planilla del informe mensual de ingresos y gastos que Economía publica el día del comunicado fiscal (16 a 18 del mes siguiente); la historia sigue viniendo de la API de datos.gob.ar, que se actualiza semanas después. Con eso octubre de 2026 entra el 27-nov en vez de esperar a la API. En los meses que tienen las dos fuentes los números son idénticos.", adr: "0443" },
      { fecha: "2026-07-02", cambio: "Indicador nuevo, creado con el índice de gestión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-10-27", cambio: "La ficha aclara que el gasto incluye los sueldos y por qué compara contra el mismo mes de 2023 y no contra diciembre, como la dotación. No cambia el cálculo." },
      { fecha: "2026-10-29", cambio: "Deja de comparar el último mes contra el mismo mes de 2023 y pasa a comparar el promedio de los últimos doce meses con el promedio de los doce meses de 2023. Así los dos lados traen los dos medios aguinaldos y el efecto se cancela. Bandas y peso no cambian.", adr: "0414" },
      { fecha: "2026-10-24", cambio: "La explicación de la tarjeta nombraba Presupuesto Abierto como fuente; el dato sale de la serie de la Secretaría de Hacienda en datos.gob.ar, base caja. La dimensión aclara que su puntaje máximo no implica una reforma del Estado completada. No cambia el cálculo.", adr: "0361" },
    ],
  },

  masa_salarial: {
    tipo: "indicador",
    id: "masa_salarial",
    cinturon: "gestion",
    rezago: "Unas dos semanas y media: Economía publica el mes entre el 16 y el 18 del mes siguiente.",
    fuente: {
      organismo: "Secretaría de Hacienda (base caja); deflactor: Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Remuneraciones del Sector Público Nacional, variación real contra el mismo mes de 2023",
      serie: "379.9_GTOS_CORR_017__49_26 + índice de precios al consumidor (IPC) 148.3_INIVELNAL_DICI_M_26 · API de datos.gob.ar",
      url: "https://www.presupuestoabierto.gob.ar/",
      acceso: "Automático: API pública de series de tiempo.",
    },
    transformaciones: [
      "Variación real contra el mismo mes de 2023, deflactada por el índice de precios al consumidor. Desde octubre de 2026 el gasto de funcionamiento ya no usa esta cuenta: compara el promedio de los últimos 12 meses contra el de 2023.",
      "Complementa a la dotación con el costo real: distingue el achicamiento genuino de la licuación nominal por inflación.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −20", puntaje: 100 },
        { banda: "−20 – −12", puntaje: 85 },
        { banda: "−12 – −5", puntaje: 65 },
        { banda: "−5 – 0", puntaje: 40 },
        { banda: "> 0", puntaje: 10 },
      ],
      puntos: [[-20, 100], [-16, 85], [-8.5, 65], [-2.5, 40], [0, 10]],
      unidadCorta: "% real frente a 2023",
      sinEjemplo: true,
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde agosto de 2026 el indicador está suspendido: se sigue relevando, pero su valor no se convierte en puntaje ni pesa en el índice de gestión. La tabla de arriba es la escala con la que puntuaba, y se conserva para que la serie histórica se pueda leer con la misma regla con que se construyó.",
      "Su peso de diseño en la dimensión de Reforma del Estado no se borró, pero desde que salió del cálculo lo absorben los dos componentes que quedan puntuando: la dotación de personal y el gasto de funcionamiento real.",
    ],
    dobleUso: "Solapamiento conceptual declarado con el componente de salarios del gasto de funcionamiento (fuentes distintas, misma dimensión).",
    limitaciones: [
      "Base caja: el calendario de pagos puede desalinear meses.",
      "Comparte el deflactor con el gasto de funcionamiento: un error del IPC mueve a los dos a la vez.",
      "Desde agosto de 2026 no integra el índice de gestión: CIGOB pidió sacarlo del cálculo por dudas sobre la forma de exponer estos datos, hasta tener certeza de las afirmaciones que permiten sostener. La tarjeta se sigue publicando con su valor mensual.",
    ],
    faltantes: "Si falta un insumo, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "Series revisables por el publicador; recalculada entera en cada actualización.",
    cambios: [
      { fecha: "2026-07-02", cambio: "Indicador nuevo, creado con el índice de gestión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-08-09", cambio: "Sale del cálculo del índice de gestión a pedido de CIGOB (dudas sobre la exposición de la fuente); la dimensión reforma_estado renormaliza sus pesos 35/25/20 → 43,75/31,25/25 entre los tres indicadores que quedan. La tarjeta se mantiene.", adr: "0186" },
      { fecha: "2026-08-25", cambio: "La ficha deja de presentar su tabla de bandas bajo «Cómo entra al índice». El indicador salió del cálculo del índice de gestión en agosto de 2026 y no puntúa, así que publicar la escala que traduce su valor a un puntaje invitaba a leer un número que ya nadie calcula. En la misma revisión se corrigió que la ficha de un indicador retirado se renderizaba como un cascarón —sin fuente, sin método, sin limitaciones y sin este historial— porque el cuerpo entero dependía de la fila de la corrida vigente, que un retirado no tiene. El valor mensual se sigue publicando y la serie no cambia.", adr: "0265" },
    ],
  },

  reestructuracion_organismos: {
    tipo: "indicador",
    id: "reestructuracion_organismos",
    cinturon: "gestion",
    rezago: "Sin rezago: conteo al día de la actualización.",
    fuente: {
      organismo: "InfoLeg (Ministerio de Justicia)",
      operacion: "Conteo de normas nacionales publicadas desde diciembre de 2023 cuyo texto contiene «disolución», filtrado caso por caso contra un registro curado",
      url: "https://servicios.infoleg.gob.ar/infolegInternet/",
      acceso: "Semiautomático: InfoLeg descubre las normas y una persona clasifica cada hallazgo en el registro curado: cuenta, no cuenta por ser ajeno a un organismo público, o no cuenta por haber sido revertido.",
    },
    transformaciones: [
      "Avance = actos de disolución o cierre VIGENTES de organismos públicos, sobre un plan de 45 (calibración declarada). No cuenta fusiones, transformaciones ni centralizaciones —difíciles de verificar caso por caso, CIGOB pidió (agosto de 2026) hablar solo de disolución o cierre— y desde agosto de 2026 tampoco cuenta un hallazgo de texto que no sea, caso por caso, el cierre vigente de un organismo público: de los 18 documentos que la búsqueda encontraba, 11 pasan el filtro (24,4% de avance); los otros 7 quedan excluidos con su motivo documentado.",
    ],
    anclas: {
      bandas: [
        { banda: "> 80", puntaje: 100 },
        { banda: "60 – 80", puntaje: 85 },
        { banda: "40 – 60", puntaje: 65 },
        { banda: "20 – 40", puntaje: 40 },
        { banda: "≤ 20", puntaje: 10 },
      ],
      puntos: [[20, 10], [30, 40], [50, 65], [70, 85], [80, 100]],
      unidadCorta: "% de avance",
      sinEjemplo: true,
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde agosto de 2026 el indicador está suspendido: su valor no se convierte en puntaje ni pesa en el índice de gestión, porque el porcentaje dividía normas por una meta documental —dos unidades distintas—. La tabla de arriba es la escala con la que puntuaba, y se conserva para poder leer la serie histórica con la misma regla con que se construyó.",
      "Su 25% de diseño de la dimensión de Reforma del Estado no se borró, pero mientras dure la suspensión lo absorben la dotación de personal y el gasto de funcionamiento real, que son los dos componentes que quedan puntuando.",
    ],
    limitaciones: [
      "El megadecreto 70/2023 no aparece en la búsqueda de texto: solo captura los actos posteriores.",
      "La calibración (originalmente 18 = 40%, 45 = plan completo) es una decisión propia validada a mano y declarada; el 45 no cambió, el numerador sí (ver el cambio de agosto de 2026 abajo).",
      "El 45 (plan completo) se fijó en mayo de 2026 contra una estimación manual descripta en ese momento como \"decretos de disolución/fusión de organismos\" — un universo más amplio que el que la etiqueta de este indicador afirma medir desde agosto de 2026. Se revisó (agosto de 2026) si había una cifra mejor: ni la Ley Bases, ni el Ministerio de Desregulación, ni la prensa publican un objetivo de organismos a cerrar en la misma unidad que este indicador mide (normas, no organismos), así que el 45 se mantiene como convención declarada, no corregida — el detalle de la búsqueda está documentado.",
      "Una búsqueda de texto por sí sola no distingue de qué habla la norma: de los 18 documentos que \"disolución\" encontraba, 3 eran ajenos a un organismo público (el procedimiento de disolución de sociedades y asociaciones civiles privadas, la disolución de una obra social sindical privada, y un producto de limpieza llamado \"Cloro Granulado Disolución Rápida\") y 4 eran actos de un paquete de decretos (461/2025 y 462/2025) que el Congreso rechazó en agosto de 2025 y quedaron abrogados — esos organismos siguen existiendo. Los 7 se excluyen, cada uno con su motivo y su norma.",
      "Si InfoLeg indexa una norma nueva con \"disolución\" que todavía nadie clasificó caso por caso, esa norma NO se suma al avance: la corrida la deja afuera y lo avisa, en vez de contarla sin revisar (que es exactamente el defecto que corrigió agosto de 2026) o descartarla en silencio.",
    ],
    faltantes: "Con el buscador caído, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "El acumulado se reevalúa completo en cada actualización.",
    cambios: [
      { fecha: "2026-05", cambio: "Automatizado desde el inicio del cinturón con la misma búsqueda." },
      { fecha: "2026-07-02", cambio: "Umbrales institucionales del índice de gestión." },
      { fecha: "2026-07-03", cambio: "Puntaje interpolado entre anclas." },
      { fecha: "2026-08-09", cambio: "Etiqueta y descripción precisadas a pedido de CIGOB: se habla solo de disolución o cierre, no de fusión/transformación/centralización. El cálculo no cambió — la búsqueda en InfoLeg siempre fue solo «disolución».", adr: "0185" },
      { fecha: "2026-08-09", cambio: "Se buscó una cifra mejor que 45 para el denominador (Ley Bases, Ministerio de Desregulación, prensa) y ninguna resultó viable; el 45 se mantiene, ahora documentado en detalle.", adr: "0185" },
      { fecha: "2026-08-09", cambio: "El conteo pasa de 18 a 11 (avance de 40,0% a 24,4%; índice de gestión de 78,7 a 76,8): la lectura caso por caso que pidió CIGOB encontró que 3 de los 18 documentos no hablaban de un organismo público y 4 eran actos de un paquete de decretos que el Congreso rechazó y quedaron sin efecto. InfoLeg sigue siendo la fuente de descubrimiento, pero cada hallazgo se contrasta ahora contra un registro curado con motivo y norma; lo que todavía nadie clasificó no cuenta y la corrida lo avisa.", adr: "0188" },
      { fecha: "2026-08-25", cambio: "Sale del índice de gestión. El 24,4% era 11 sobre 45, y ninguno de los dos números servía: el 11 cuenta NORMAS —que afectan unas 18 entidades— y el 45 es una convención documental, no una meta oficial; además el buscador se salteaba cierres conocidos como el del Ente Nacional de Obras Hídricas de Saneamiento. Libera su 25% de la dimensión de Reforma del Estado, que se reparte entre dotación y gasto de funcionamiento conservando la proporción 7:5. Se conserva el inventario de entidades y actos como insumo del rediseño. Vuelve cuando numerador y denominador compartan unidad y el universo esté cerrado.", adr: "0247" },
    ],
  },

  fal_modernizacion_laboral: {
    tipo: "indicador",
    id: "fal_modernizacion_laboral",
    cinturon: "gestion",
    rezago: "La Comisión Nacional de Valores (CNV) se consulta automáticamente; las normas y el estado judicial dependen de revisiones manuales fechadas. Que una resolución esté publicada no garantiza que el registro local ya la incorpore. La tarjeta distingue las tres fechas y la fecha de evaluación no certifica una revisión integral de ese día.",
    fuente: {
      organismo: "InfoLeg y Boletín Oficial — Ley 27.802, Decreto 408/2026, Resolución General 1167/2026 de la CNV y Resolución General 5907/2026 de la Agencia de Recaudación y Control Aduanero (ARCA) · estado judicial de la Ley 27.802 · bancos · CNV (registro de fondos comunes de inversión)",
      operacion: "Avance del Fondo de Asistencia Laboral: cinco hitos de construcción del régimen (18% cada uno, 90% en total) + adopción efectiva (10%)",
      url: "https://www.infoleg.gob.ar/",
      acceso: "Semiautomático: los actos normativos y las suspensiones judiciales se verifican y asientan en un registro versionado; los fondos registrados en la Comisión Nacional de Valores se leen automáticamente. Las menciones del instrumento en el Boletín Oficial y el conteo amplio de fondos de cese se muestran como contexto y no inciden en el puntaje.",
    },
    transformaciones: [
      "La construcción del régimen vale el noventa por ciento y se reparte en cinco hitos de dieciocho puntos cada uno: la Ley 27.802 de Modernización Laboral (publicada el 6 de marzo de 2026), el Decreto 408/2026 que la reglamenta (1 de junio), la Resolución General 1167/2026 de la Comisión Nacional de Valores que reglamenta los productos de inversión del Fondo (17 de septiembre), la Resolución General 5907/2026 de la Agencia de Recaudación y Control Aduanero que regula la recaudación y la derivación de los aportes (1 de octubre) y la oferta del producto por los bancos (verificada en octubre en las páginas del Banco Nación y del Banco Ciudad).",
      "La ley y el decreto cuentan sólo mientras no estén suspendidos por una resolución judicial con efecto general: entre el 30 de marzo y el 23 de abril de 2026 la ley estuvo suspendida y no contó.",
      "La adopción efectiva vale el diez por ciento restante y se cumple cuando existe al menos un Fondo de Asistencia Laboral inscripto en el registro de la Comisión Nacional de Valores, lo que sólo puede ocurrir desde que el régimen entra en vigencia, el 1 de diciembre de 2026 (Decreto 1228/2026). Se cuenta sólo la denominación del régimen de la Ley 27.802: el «fondo de cese laboral» de la industria de la construcción no es adopción del Fondo.",
      "La serie mensual se reconstruye con la misma regla desde diciembre de 2023 y se evalúa al cierre de cada mes, de modo que un hecho del día 30 cuenta en ese mes. El mes en curso es la excepción: se evalúa el día de la actualización, como la tarjeta.",
      "El avance (0–100) y el puntaje del índice son dos números distintos: el puntaje sale de pasar el avance por las anclas de abajo. Con los cinco hitos cumplidos el avance es 90 y el puntaje, 100.",
    ],
    anclas: {
      bandas: [
        { banda: "≥ 90", puntaje: 100 },
        { banda: "62,5 – 90 (ancla 80 en 76,25)", puntaje: 80 },
        { banda: "37,5 – 62,5 (ancla 55 en 50)", puntaje: 55 },
        { banda: "10 – 37,5 (ancla 30 en 23,75)", puntaje: 30 },
        { banda: "≤ 10", puntaje: 10 },
      ],
      puntos: [[10, 10], [23.75, 30], [50, 55], [76.25, 80], [90, 100]],
      unidadCorta: "Avance de la puesta en marcha (0-100)",
    },
    dobleUso: "La dimensión también incluye, un cuarto cada una, la siniestralidad laboral registrada en el sistema de riesgos del trabajo (accidentes y enfermedades con días de baja, en todo el país) y los juicios que se inician en la Justicia Nacional del Trabajo de la Capital. Describen la siniestralidad y la conflictividad laboral; su evolución no es una medición directa del resultado del Fondo ni de su efecto causal.",
    limitaciones: [
      "Mide el instrumento, no su efecto sobre el mercado de trabajo. Que el Fondo llegue a existir, rija y tenga vehículos inscriptos no dice cuántos trabajadores quedan cubiertos ni cuánto cambia el costo de despedir. Las otras dos medidas de la misma dimensión, un cuarto cada una, tampoco lo verifican: la siniestralidad cuenta accidentes y enfermedades registrados y los juicios de la Capital cuentan juicios iniciados, no su causa.",
      "La adopción entra como un hecho binario —hay al menos un fondo inscripto o no lo hay— y por lo tanto es gruesa: no distingue un fondo de doscientos. Se prefirió así antes que volver a un pleno provisorio como el de las menciones del Boletín Oficial, que fijaba en cuatrocientas veinte el equivalente a una adopción plena sin ninguna serie que lo respaldara.",
      "El registro de la Comisión Nacional de Valores publica el stock del día de la consulta y no su historia, de modo que la etapa de adopción no puede reconstruirse hacia atrás. Mientras no exista un primer fondo eso no cambia ningún valor; cuando exista habrá que fechar el alta como están fechadas las normas.",
      "Sólo se asientan las suspensiones judiciales de alcance general. Una cautelar de alcance individual no altera si el régimen rige para todos y por lo tanto no mueve el indicador, aunque sí describa un conflicto real.",
    ],
    faltantes: "El archivo local puede estar ausente, ilegible o incompleto; una consulta CNV exitosa no subsana omisiones judiciales. Si el registro o sus fechas no son válidos, o falla CNV, el colector devuelve ausencia y el proceso conserva el último dato como caché, si existe. No se imputa adopción cero por una consulta fallida.",
    revisiones: "Las fechas de revisión normativa y judicial sólo cambian cuando se actualiza el registro curado con evidencia; se conservan al consultar CNV. La reconstrucción de la serie utiliza ese registro, por lo que no garantiza que contenga toda resolución posterior.",
    cambios: [
      { fecha: "2026-10-26", cambio: "A propuesta de la auditoría de CiGob, la construcción pasa a cinco hitos de 18 % cada uno: a la ley y el decreto se suman la RG CNV 1167/2026, la RG ARCA 5907/2026 y la oferta de los bancos. La adopción (primer fondo inscripto en la CNV) vale el 10 % restante y la entrada en vigencia deja de pesar por sí misma. El avance pasa de 50 a 90 y el puntaje, de 55 a 100. Cambia la regla de agosto, que contaba sólo lo que rige.", adr: "0370" },
      { fecha: "2026-09-08", cambio: "Se muestran fechas separadas de revisión normativa, judicial y consulta CNV; se retiran las garantías de ausencia de rezago y de integridad del archivo local. Se corrige la presentación de la litigiosidad del sistema de riesgos del trabajo como resultado directo del Fondo de Asistencia Laboral.", adr: "0305" },
      { fecha: "2026-08-21", cambio: "Vuelve a medir si la reforma rige y no sólo si se dictó, en tres etapas: construcción normativa vigente, entrada en vigencia y adopción. Un acto suspendido judicialmente deja de contar mientras dure la suspensión. El cambio revierte la decisión editorial de julio, que había dado el máximo puntaje por haber dictado la ley y su reglamentación: aquella decisión se tomó sin la evidencia que apareció después. La base de desregulaciones de Chequeado y elDiarioAR califica de impacto nulo a las doce medidas del sector Trabajo y Seguridad Social —el capítulo laboral del decreto 70/2023, frenado en tribunales—, el subíndice de libertad laboral de Heritage no registra variación neta en tres ediciones, y la propia Ley 27.802 estuvo suspendida con alcance general entre el 30 de marzo y el 23 de abril de 2026, con la acción de inconstitucionalidad todavía en trámite. El indicador pasa de cien a cincuenta, su puntaje de cien a cincuenta y cinco, la dimensión de 80,4 a 57,9 y el índice de gestión baja 3,4 puntos: el cambio empeora el número y se registra con la misma vara con la que se registró la subida.", adr: "0228" },
      { fecha: "2026-07-26", cambio: "Pasa a contar los dos actos fundamentales del Fondo —la ley y su reglamentación—, cincuenta puntos cada uno, por decisión editorial y a propuesta de una revisión externa del cinturón, que sostenía que sancionar y reglamentar agotaba lo que el Gobierno podía cumplir hasta la vigencia. El valor saltó de 40,2 a cien y el puntaje de 30,8 a cien. Quedó declarado que el indicador dejaba de discriminar, porque los dos actos ya habían ocurrido y no podían deshacerse.", adr: "0142" },
      { fecha: "2026-07-20", cambio: "Pasa a medirse en tres etapas —construcción normativa, vigencia y adopción— a partir de una revisión externa del cinturón, que observó que el indicador informaba un valor cercano a cero por una razón de cronograma legal y no de gestión: medía la adopción de un instrumento que todavía no podía adoptarse. Con la escala anterior el valor era 0,4 sobre 100; con la nueva es 40,2, que corresponde a un instrumento íntegramente construido y en espera de entrar en vigencia. Las bandas se recalibraron porque cambió lo que la escala mide, no para mover el puntaje: sobre la escala nueva, las anclas viejas habrían dado 75 a un instrumento que nadie usa." },
      { fecha: "2026-05", cambio: "Versión inicial como carga manual de etapas implementadas." },
      { fecha: "2026-07-02", cambio: "Compuesto del documento institucional renormalizado a lo medible, con el registro CNV automático." },
      { fecha: "2026-07-03", cambio: "La litigiosidad se separa como indicador propio de la dimensión. Después, la cobertura se automatizó vía menciones del Boletín Oficial con calibración anclada." },
      { fecha: "2026-07-15", cambio: "La cobertura pasa a contar las menciones del Fondo de Asistencia Laboral (Ley 27.802) desde marzo de 2026, distinguiéndolo del régimen homónimo de la construcción. La serie histórica arranca en cero con la creación del régimen." },
      { fecha: "2026-07-25", cambio: "Su peso dentro de la dimensión baja del setenta al cincuenta por ciento, a propuesta de una revisión externa: la dimensión mide un instrumento y su resultado, y no había razón para que el instrumento pesara más del doble que el resultado. El cambio mejora el puntaje de la dimensión, porque la litigiosidad venía puntuando más alto que el fondo; se deja dicho para que la decisión pueda discutirse por su argumento y no por su efecto." },
      { fecha: "2026-08-29", cambio: "El valor de respaldo seguía en 0,4, de la fórmula anterior a la recalibración del 21 de agosto de 2026. Se corrigió a 50 sobre el índice 0-100 vigente —los dos actos fundamentales vigentes, el régimen todavía sin regir y sin FAL registrado en la CNV— y el respaldo dejó de tener prioridad sobre el último valor en vivo.", adr: "0269,0228" },
      { fecha: "2026-10-20", cambio: "La entrada en vigencia del régimen pasa del 1 de noviembre al 1 de diciembre de 2026: el Decreto 1228/2026, publicado ese día, la prorrogó un mes y además duplicó el período de carencia, de seis a doce meses, que no incide en el indicador. El puntaje no cambia —la etapa de vigencia seguía sin cumplirse—, pero se cumple un mes más tarde. Se revisó también el estado judicial: no hay sentencia de fondo ni suspensión general de los artículos del fondo." },
      { fecha: "2026-10-24", cambio: "La tarjeta muestra por separado el avance (50) y el puntaje del índice (55). Una revisión externa propuso llevar el avance a 90 por las normas de la CNV y de ARCA y las ofertas de los bancos; no se adopta: esas normas operativizan un régimen ya construido, y los bancos ofrecen adherirse a fondos que no funcionan hasta el 1 de diciembre (cartas de intención y anuncios, ninguno inscripto). Contarlas como adopción antes de que el régimen rija contradiría la regla del indicador, que cuenta lo que rige y no lo anunciado. Queda en revisión. El detector de fondos inscriptos pasa a reconocer también los nombres con la sigla FAL, como los anunciados, y no sólo los que dicen «Asistencia Laboral».", adr: "0361" },
    ],
  },

  litigiosidad_laboral: {
    tipo: "indicador",
    id: "litigiosidad_laboral",
    cinturon: "gestion",
    rezago: "La serie oficial de juicios se publica con 3-4 meses de rezago.",
    fuente: {
      organismo: "SRT — Superintendencia de Riesgos del Trabajo",
      operacion: "Serie histórica de litigiosidad: ingresos de juicios del sistema de riesgos del trabajo, total sistema",
      serie: "Planilla oficial «Juicios - Total Sistema» (serie mensual desde 2010)",
      url: "https://www.srt.gob.ar/estadisticas/",
      acceso: "Automático: lectura de la planilla oficial.",
    },
    transformaciones: [
      "Variación porcentual del acumulado de 12 meses contra los 12 meses previos, con 24 meses consecutivos y valores válidos. Una caída indica menos juicios notificados en ese universo; no identifica por sí sola su causa ni el mérito de los reclamos.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −15", puntaje: 100 },
        { banda: "−15 – −5", puntaje: 85 },
        { banda: "−5 – 5", puntaje: 65 },
        { banda: "5 – 20", puntaje: 40 },
        { banda: "> 20", puntaje: 10 },
      ],
      puntos: [[-15, 100], [-10, 85], [0, 65], [12.5, 40], [20, 10]],
      unidadCorta: "% (12 meses frente a los 12 meses previos)",
    },
    incidenciaTexto: [
      "ESTA ESCALA YA NO SE APLICA. Desde octubre de 2026 el indicador no integra el índice de gestión: la dirección de CiGob pidió medir los accidentes y enfermedades que registra el sistema de riesgos del trabajo y no los juicios que genera. La tabla de arriba es la escala con la que puntuaba hasta entonces, y se conserva para leer la serie histórica, que se sigue calculando.",
      "Hasta octubre de 2026 integró la dimensión de reforma laboral. Su lugar lo ocupa ahora la siniestralidad laboral, con la misma escala.",
    ],
    dobleUso: "Ya no integra la dimensión de reforma laboral: su cuarto lo tomó la siniestralidad registrada en el mismo sistema. El dato se sigue calculando y la serie se conserva.",
    limitaciones: [
      "Son juicios del sistema de riesgos del trabajo, no el canal indemnizatorio del Fondo de Asistencia Laboral. No demuestra causalidad entre la reforma y el número de juicios; pueden cambiar exposición al riesgo, empleo, acceso a la justicia y tiempos de notificación.",
      "La ventana de 12 contra 12 meses reacciona lento a los quiebres.",
      "Julio trae siempre la mitad de juicios que junio por la feria judicial de invierno (la proporción es la misma desde 2016): un mes de julio bajo no es un dato incompleto.",
    ],
    faltantes: "Con la planilla caída, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "La fuente puede revisar meses; la planilla completa se relee en cada actualización.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Vuelve a salir del índice y de la tarjeta: la dirección de CiGob (Marcos) pidió medir la siniestralidad registrada en el sistema de riesgos del trabajo y no los juicios del sistema. Su 25% de la reforma laboral pasa a la siniestralidad laboral, con la misma escala. El dato se sigue calculando.", adr: "0385" },
      { fecha: "2026-10-27", cambio: "Vuelve al índice y a la tarjeta, con 25% de la reforma laboral: la reunión con la dirección de CiGob acordó medir el resultado con las dos series de juicios, y ésta es la única nacional y mensual. La ficha aclara que cuenta accidentes y enfermedades, no despidos.", adr: "0379" },
      { fecha: "2026-10-26", cambio: "Sale del índice y deja de publicarse como tarjeta: son juicios por accidentes y enfermedades del trabajo y la reforma apunta a los despidos. El dato se sigue relevando. Reforma laboral queda 50 % Fondo de Asistencia Laboral y 50 % juicios de la Justicia Nacional del Trabajo.", adr: "0369" },
      { fecha: "2026-09-08", cambio: "Tarjeta e historia exigen 24 meses consecutivos y valores válidos. Se aclara que los juicios del sistema de riesgos del trabajo no identifican resultados del Fondo de Asistencia Laboral ni el mérito de los reclamos.", adr: "0285" },
      { fecha: "2026-07-02", cambio: "Alta como indicador de contexto, fuera del índice." },
      { fecha: "2026-07-03", cambio: "Entra al índice de gestión (reforma laboral, 30% interno): es el resultado que la reforma persigue y complementa al instrumento." },
      { fecha: "2026-10-24", cambio: "El rótulo pasa de «Litigiosidad laboral (SRT)» a «Juicios por riesgos del trabajo (SRT)», que es lo que la serie cuenta: no incluye los juicios por despido. Se anota la caída estacional de julio por la feria judicial. No cambia el cálculo.", adr: "0361" },
      { fecha: "2026-10-26", cambio: "Su peso en la reforma laboral baja de 50% a 25%: el otro 25% lo toman los juicios de la Justicia Nacional del Trabajo (Capital), que pidió la auditoría de CiGob. El Fondo de Asistencia Laboral sigue con la mitad. No cambia el cálculo de este indicador.", adr: "0365" },
    ],
  },

  siniestralidad_laboral: {
    tipo: "indicador",
    id: "siniestralidad_laboral",
    cinturon: "gestion",
    rezago: "Trimestral. El informe provisorio sale entre dos y tres meses después del cierre del período (el de enero a junio de 2026 dice «elaboración: septiembre»; el de enero a marzo de 2025 ya estaba publicado el 13 de julio de 2025). La serie anual se actualiza una vez por año.",
    fuente: {
      organismo: "SRT — Superintendencia de Riesgos del Trabajo",
      operacion: "Informe provisorio de accidentabilidad laboral (Cuadro 1: personas trabajadoras cubiertas y casos de accidentes de trabajo y enfermedades profesionales con días de baja o secuelas incapacitantes, sin accidentes in itinere, total del sistema) y Serie histórica de indicadores de AT y EP (índice de incidencia por mil cubiertos, Revisión 4)",
      serie: "Informe provisorio, acumulado del año, tres años por edición; serie anual 2019-2025",
      url: "https://www.srt.gob.ar/estadisticas/acc_informe_provisorio.php",
      acceso: "Automático: lectura del PDF vigente y de la planilla anual. El informe se publica siempre en la misma dirección y se sobrescribe, así que cada edición leída se guarda en un registro propio.",
    },
    transformaciones: [
      "Índice de incidencia = casos de accidentes de trabajo y enfermedades profesionales con días de baja o secuelas incapacitantes (sin in itinere) por cada mil personas trabajadoras cubiertas, total del sistema (unidades productivas más casas particulares).",
      "El valor es la variación porcentual del índice del período acumulado del año contra el mismo período del año anterior. Ejemplo con el informe de enero a junio de 2026, el vigente al redactar la ficha: (149.066 / 9.991.247) contra (159.671 / 10.167.202), o sea 14,92 contra 15,70 por mil, una baja del 5,0 %.",
      "La serie combina un punto por año (año completo contra el anterior, de la Serie histórica, fechado en diciembre) con un punto por cada informe provisorio leído (período acumulado, fechado el primer día de su último mes). Es escalonada: cada mes muestra el último punto, hasta que sale el siguiente.",
      "El colector verifica que unidades productivas más casas particulares den el total y que las variaciones que el propio informe imprime en su Cuadro 2 coincidan con las que salen de sus cifras. Si algo no cierra, no publica un valor dudoso: conserva el último.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −15", puntaje: 100 },
        { banda: "−15 – −5", puntaje: 85 },
        { banda: "−5 – 5", puntaje: 65 },
        { banda: "5 – 20", puntaje: 40 },
        { banda: "> 20", puntaje: 10 },
      ],
      puntos: [[-15, 100], [-10, 85], [0, 65], [12.5, 40], [20, 10]],
      unidadCorta: "% frente al año anterior",
    },
    dobleUso: "Es un cuarto de la dimensión de reforma laboral, con el Fondo de Asistencia Laboral (la mitad) y los juicios de la Justicia Nacional del Trabajo (otro cuarto). Reemplaza a los juicios del sistema de riesgos del trabajo, que dejaron de integrar el índice.",
    limitaciones: [
      "La escala es una convención, no una calibración: toma los cortes de los juicios (−15, −5, +5 y +20 %) porque la serie de la SRT da sólo seis variaciones anuales (2020-2025) y no alcanza para calibrar una propia. El rango observado va de −31 % (2020, pandemia) a +32 % (2021, rebote) y entre −11 % y +8 % después.",
      "Es un indicador de resultado, no de causa: la siniestralidad cambia con el empleo registrado, la composición del empleo, la actividad y la cantidad de casos que se denuncian o se registran. No permite atribuir sus subas o bajas a la reforma laboral.",
      "Los informes provisorios no esperan el tiempo de consolidación de los anuales y la SRT los declara provisorios: pueden revisarse al consolidarse. Por eso cada variación compara dentro de la misma edición, y los puntos anuales y los provisorios no se mezclan en una cuenta.",
      "Cuenta las personas cubiertas por el sistema (promedio del período), no la población ocupada: el empleo no registrado queda fuera, de modo que una baja puede reflejar menos cobertura y no menos accidentes.",
      "Con dos puntos por año a lo sumo, la serie es escalonada y reacciona despacio.",
    ],
    faltantes: "Si el informe cambia de diseño o sus cifras no cierran, el colector no publica un valor nuevo y se mantiene el último, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "El informe provisorio vigente se relee en cada actualización y la edición se guarda en un registro propio, con los tres años de su cuadro. Las ediciones anteriores no se vuelven a pedir a la fuente, que las sobrescribe.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Alta en el índice de gestión, con 25 % de la reforma laboral, a pedido de la dirección de CiGob (Marcos): mide la siniestralidad registrada en el sistema de riesgos del trabajo y no los juicios que genera. Ocupa el lugar de los juicios por riesgos del trabajo, con la misma escala.", adr: "0385" },
    ],
  },

  juicios_trabajo_capital: {
    tipo: "indicador",
    id: "juicios_trabajo_capital",
    cinturon: "gestion",
    rezago: "Semestral. El primer semestre se publica en el segundo semestre del mismo año; el segundo, hacia mayo del año siguiente (el de 2025 trae «datos actualizados al 20 de mayo de 2026»).",
    fuente: {
      organismo: "Consejo de la Magistratura — Oficina de Estadísticas del Poder Judicial de la Nación",
      operacion: "Justicia Nacional del Trabajo: expedientes entrados en primera instancia (80 juzgados nacionales del trabajo), resumen de trámite de expedientes por semestre",
      serie: "Datos abiertos «Resumen - Trámite de expedientes», por semestre, desde 2023",
      url: "https://estadisticas.pjn.gov.ar/datos_estadisticos/datos_estadisticos.php",
      acceso: "Automático: lectura de las planillas de datos abiertos que ofrece el formulario de la Oficina de Estadísticas (Fuero del Trabajo).",
    },
    transformaciones: [
      "Se suma el total de expedientes entrados en primera instancia de los dos últimos semestres publicados y se compara con los dos anteriores: variación porcentual de 12 meses contra 12 meses. Cada semestre trae una feria judicial (enero y julio), así que comparar años móviles no la distorsiona.",
      "La serie arranca en diciembre de 2024, porque los datos por semestre empiezan en 2023 y la comparación pide cuatro semestres. Es escalonada: cada mes muestra el último semestre cerrado, hasta que cierra el siguiente.",
      "Si falta un semestre intermedio, se usa la última ventana de cuatro semestres completa.",
    ],
    anclas: {
      bandas: [
        { banda: "≤ −15", puntaje: 100 },
        { banda: "−15 – −5", puntaje: 85 },
        { banda: "−5 – 5", puntaje: 65 },
        { banda: "5 – 20", puntaje: 40 },
        { banda: "> 20", puntaje: 10 },
      ],
      puntos: [[-15, 100], [-10, 85], [0, 65], [12.5, 40], [20, 10]],
      unidadCorta: "% (12 meses frente a los 12 meses previos)",
    },
    dobleUso: "Comparte la dimensión de reforma laboral con el Fondo de Asistencia Laboral (la mitad) y con la siniestralidad laboral registrada por la Superintendencia de Riesgos del Trabajo (SRT) (un cuarto). La siniestralidad cubre todo el país pero cuenta accidentes y enfermedades; ésta cuenta todos los juicios laborales, despidos incluidos, pero sólo los de la Capital.",
    limitaciones: [
      "Sólo la Capital: la Justicia Nacional del Trabajo no incluye los juzgados laborales de las provincias.",
      "Cuenta juicios iniciados, no su resultado ni su mérito, y no permite atribuir a la reforma las subas o bajas: pesan también el empleo, los despidos y los tiempos de los abogados.",
      "La escala de puntaje es la que usaron los juicios por riesgos del trabajo y la que usa la siniestralidad laboral. La serie propia arranca en 2023 y no alcanza para calibrar una.",
      "Al ser semestral, el dato puede tener casi un año de antigüedad antes de que salga el siguiente.",
    ],
    faltantes: "Con la fuente caída, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan.",
    revisiones: "La Oficina puede corregir semestres ya publicados; todas las planillas se releen en cada actualización.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Sigue pesando un cuarto de la reforma laboral; el otro cuarto, que eran los juicios por riesgos del trabajo, pasa a la siniestralidad laboral. No cambia el cálculo de este indicador.", adr: "0385" },
      { fecha: "2026-10-27", cambio: "Vuelve a pesar un cuarto de la reforma laboral: regresan los juicios por riesgos del trabajo, como acordó la reunión del 26 de octubre.", adr: "0379" },
      { fecha: "2026-10-26", cambio: "Pasa a pesar la mitad de la reforma laboral: salen los juicios por riesgos del trabajo, que no incluyen los despidos.", adr: "0369" },
      { fecha: "2026-10-26", cambio: "Alta en el índice de gestión, con 25% de la reforma laboral, a pedido de la auditoría de CiGob, que citaba 55.337 juicios en 2024 y 58.504 en 2025: son los entrados en primera instancia de esta fuente.", adr: "0365" },
    ],
  },

  privatizaciones: {
    tipo: "indicador",
    id: "privatizaciones",
    cinturon: "gestion",
    rezago: "Fecha de la última modificación del registro curado. El seguimiento quincenal es la frecuencia prevista; una revisión parcial no acredita actualidad de todas las empresas.",
    fuente: {
      organismo: "Boletín Oficial y Comisión Nacional de Valores (CNV) (hechos) + Fundación CIGOB (curaduría del registro)",
      operacion: "Avance de la cartera de privatizaciones de la Ley Bases por etapas 0-4 (sin definir → preparatoria → pliegos → licitación/adjudicación → cerrada), ocho empresas. Corredores Viales queda fuera: su privatización es la concesión de la red vial, que mide el indicador de concesiones de infraestructura",
      url: "https://www.boletinoficial.gob.ar/",
      acceso: "Registro curado a mano con normas del Boletín Oficial, comunicaciones del emisor en CNV y detector de posibles novedades. El detector no asigna etapas; sus hallazgos necesitan revisión y pueden incluir falsos positivos.",
    },
    transformaciones: [
      "Cada empresa recibe una etapa 0-4 con el documento primario que la respalda; el avance es el promedio de etapas sobre 4, en porcentaje.",
      "La serie histórica se reconstruye con las transiciones de etapa fechadas por el hecho documentado, distinguiendo autorización, adjudicación y cierre efectivo.",
    ],
    anclas: {
      bandas: [
        { banda: "> 75", puntaje: 100 },
        { banda: "55 – 75", puntaje: 85 },
        { banda: "35 – 55", puntaje: 65 },
        { banda: "15 – 35", puntaje: 40 },
        { banda: "≤ 15", puntaje: 10 },
      ],
      puntos: [[15, 10], [25, 40], [45, 65], [65, 85], [75, 100]],
      unidadCorta: "% de avance",
    },
    dobleUso: "No comparte hechos con las concesiones de infraestructura: Corredores Viales, cuya privatización es la concesión por peaje de la red vial, salió de la cartera en octubre de 2026 para que los actos de la Red Federal de Concesiones (por ejemplo la Resolución ST 80/2025) se cuenten una sola vez, en el indicador de concesiones.",
    limitaciones: [
      "La asignación de etapas requiere curaduría del analista con documentos primarios citados en el registro; no es una medición automática de ventas cerradas.",
      "La escala 0-4 discretiza procesos continuos.",
      "Las empresas pesan igual: el porcentaje no mide valor de activos vendido ni recaudación. Las etapas intermedias conservan juicios del analista; una licitación desierta debe constar en el hito aunque la etapa histórica no se haya rebajado.",
    ],
    faltantes: "Sin registro disponible, se mantiene el último valor disponible, señalado como desactualizado; sin dato, los pesos de la dimensión se renormalizan. Si falla la búsqueda de novedades o la lectura de una norma, se conserva el avance curado y se declara consulta incompleta; los avisos previos no se borran por un fallo. Una corrida sin fallos detectados tampoco certifica exhaustividad de actos o cobros.",
    revisiones: "Frecuencia quincenal prevista; cada modificación debe conservar su fuente y fecha. La serie avisa si el estado vivo no reconcilia con las transiciones fechadas.",
    cambios: [
      { fecha: "2026-10-28", cambio: "Corredores Viales sale de la cartera: su privatización es la concesión por peaje de la red vial, que el indicador de concesiones de infraestructura ya mide en km adjudicados dentro de la misma dimensión, y contarla en los dos sumaba dos veces los mismos actos. La cartera queda en ocho empresas y la serie entera se recalcula sin ella; con las etapas de octubre de 2026 el avance pasa de 55,6% a 53,1%.", adr: "0407" },
      { fecha: "2026-09-08", cambio: "Transener: el cierre comunicado en CNV el 28-ago se incorpora en agosto, no junio. La autorización regulatoria de junio no acreditaba perfeccionamiento. Se conserva la etapa actual 4 y se corrigen junio y julio históricos." },
      { fecha: "2026-09-08", cambio: "El detector verifica menciones de empresas en el texto de la norma y reintenta lecturas vacías; los avisos no actualizan etapas automáticamente.", adr: "0277" },
      { fecha: "2026-05", cambio: "Versión inicial como carga manual (porcentaje de empresas privatizadas)." },
      { fecha: "2026-07-02", cambio: "Pasa al esquema de etapas 0-4 del documento institucional, con registro curado por empresa." },
      { fecha: "2026-07-03", cambio: "Serie histórica reconstruida por hitos fechados del Boletín Oficial. Puntaje interpolado entre anclas." },
    ],
  },

  rigi_inversiones: {
    tipo: "indicador",
    id: "rigi_inversiones",
    cinturon: "gestion",
    rezago: "Sin rezago: foto de la plataforma oficial al día de la actualización.",
    fuente: {
      organismo: "Ministerio de Economía — plataforma oficial del Régimen de Incentivo para Grandes Inversiones (RIGI)",
      operacion: "Régimen de Incentivo a Grandes Inversiones: inversión aprobada sobre la promesa de US$ 100.000 millones",
      serie: "Planilla pública que alimenta el mapa oficial del RIGI (pestañas de proyectos aprobados y en evaluación)",
      url: "https://www.argentina.gob.ar/economia/rigi",
      acceso: "Automático: lectura de la planilla pública de la plataforma oficial; las fechas de aprobación se toman del Boletín Oficial solo para proyectos nuevos.",
    },
    transformaciones: [
      "Avance = inversión aprobada / US$ 100.000 millones (la promesa de inversión que toma el equipo), en porcentaje. Lo que está en evaluación se informa pero no puntúa.",
      "Los proyectos multi-provincia cuentan una sola vez (mismo criterio que el sitio oficial).",
      "La serie histórica es la inversión aprobada acumulada, fechada por la norma de aprobación de cada proyecto.",
    ],
    anclas: {
      bandas: [
        { banda: "> 75", puntaje: 100 },
        { banda: "55 – 75", puntaje: 85 },
        { banda: "35 – 55", puntaje: 65 },
        { banda: "15 – 35", puntaje: 40 },
        { banda: "≤ 15", puntaje: 10 },
      ],
      puntos: [[15, 10], [25, 40], [45, 65], [65, 85], [75, 100]],
      unidadCorta: "% de la promesa",
    },
    limitaciones: [
      "La promesa de US$ 100.000 millones es una convención del equipo, no una meta oficial publicada con fecha.",
      "La escala es una convención declarada: la misma de medidor de avance que usan las concesiones y las privatizaciones, no una calibración sobre el dato.",
      "No existe fuente estructurada de inversión efectivamente desembolsada: la inversión aprobada es lo más cercano al hecho, y se declara como tal.",
      "Depende de que la planilla oficial siga pública y con el mismo esquema (ya cambió una vez y la lectura se adaptó).",
    ],
    faltantes: "Con la plataforma caída, cae a una aproximación por conteo de resoluciones oficiales (marcada como desactualizada); agotado eso, se mantiene el último valor disponible y los pesos se renormalizan.",
    revisiones: "La plataforma se actualiza sin registro de cambios; las fechas de aprobación quedan fijadas con su norma.",
    cambios: [
      { fecha: "2026-11-03", cambio: "Pasa a medir la inversión aprobada sobre la promesa de US$ 100.000 millones, en lugar de sobre la cartera (aprobada + en evaluación): el denominador ya no se mueve con lo que se presenta. La escala no cambia. Con US$ 76.173 millones aprobados, el valor pasa de 34,9% a 76,2% y el puntaje de 52,4 a 100. El mes publicado toma lo aprobado al último día del mes.", adr: "0419" },
      { fecha: "2026-10-28", cambio: "Pasa a la escala de las concesiones y las privatizaciones (anclas 15 → 10 · 25 → 40 · 45 → 65 · 65 → 85 · 75 → 100), declarada como convención. La anterior (10 → 10 · 60 → 100) se había fijado mirando el 22,1% de junio de 2026. Con el 36,4% de octubre de 2026 el puntaje pasa de 69,5 a 54,2. Se agrega que el porcentaje mide sobre todo la demora en aprobar.", adr: "0406" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Grandes inversiones aprobadas», sin sigla, y la descripción aclara que el porcentaje baja cuando entran proyectos nuevos en evaluación. No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-05", cambio: "Versión inicial por conteo de resoluciones (aproximación)." },
      { fecha: "2026-06-30", cambio: "Pasa a la plataforma oficial del Ministerio de Economía: inversión aprobada sobre la cartera total, con montos reales." },
      { fecha: "2026-07-02", cambio: "Umbrales institucionales del índice de gestión; después, puntaje interpolado entre anclas." },
      { fecha: "2026-10-24", cambio: "El rótulo pasa a «Inversiones RIGI aprobadas»: mide aprobaciones administrativas, no inversión ejecutada. Se corrige además la edición mensual rehecha, que publicaba el monto aprobado en millones de dólares (49.766) como si fuera el porcentaje de la cartera; la tarjeta vuelve a tomar el porcentaje de su foto del mes.", adr: "0361" },
    ],
  },

  concesiones_infraestructura: {
    tipo: "indicador",
    id: "concesiones_infraestructura",
    cinturon: "gestion",
    rezago: "Es el tiempo entre la resolución de adjudicación y su carga en el archivo del proyecto (días). La fecha del dato es la de la última consulta a CONTRAT.AR; si esa consulta no está disponible, la de la resolución más reciente registrada. La firma de contratos y la toma de posesión ocurren semanas después de la adjudicación y no entran en el cálculo.",
    fuente: {
      organismo: "Boletín Oficial vía InfoLeg + Vialidad Nacional (Red Federal de Concesiones); CONTRAT.AR sólo como detector",
      operacion: "Porcentaje de los kilómetros de las etapas licitadas de la Red Federal de Concesiones (I, II, II-B y III; 9.091 km en 16 tramos) cuya adjudicación consta en una resolución del Boletín Oficial. Mide la adjudicación; no la firma del contrato, la toma de posesión ni la obra. No es la red vial nacional: esos kilómetros son cerca del 23% de ella.",
      url: "https://www.argentina.gob.ar/transporte/vialidad-nacional/red-federal-de-concesiones",
      acceso: "Automático: el estado de cada etapa sale de las resoluciones del Boletín Oficial registradas en un archivo fechado del proyecto, y el kilometraje, de la página de Vialidad. CONTRAT.AR solo se consulta como detector: si lista un proceso que el archivo no conoce (por ejemplo una Etapa IV), avisa; si no responde, el indicador se calcula igual. Un acto publicado prevalece sobre el estado atrasado del portal.",
    },
    transformaciones: [
      "Una etapa suma el 100% de sus kilómetros cuando existe la resolución del Boletín Oficial que adjudica su proceso, registrada en el archivo fechado del proyecto. Que CONTRAT.AR muestre un proceso adjudicado no suma: sólo avisa de procesos que el archivo todavía no conoce.",
      "La serie histórica es escalonada, por hitos de adjudicación fechados con su norma.",
    ],
    anclas: {
      bandas: [
        { banda: "> 75", puntaje: 100 },
        { banda: "55 – 75", puntaje: 85 },
        { banda: "35 – 55", puntaje: 65 },
        { banda: "15 – 35", puntaje: 40 },
        { banda: "≤ 15", puntaje: 10 },
      ],
      puntos: [[15, 10], [25, 40], [45, 65], [65, 85], [75, 100]],
      unidadCorta: "% de km",
    },
    dobleUso: "No comparte hechos con las privatizaciones: desde octubre de 2026 Corredores Viales no integra esa cartera, así que las adjudicaciones de la Red Federal de Concesiones (por ejemplo la Resolución ST 80/2025) cuentan sólo acá.",
    limitaciones: [
      "El 100% significa «todo lo licitado está adjudicado», no «la red está concesionada» ni operando. A octubre de 2026 la toma de posesión consta en 7.843 de los 9.091 km; la de dos tramos de la Etapa II-B (Puntano y Portuario Norte, 1.248 km) no pudo confirmarse en fuente oficial.",
      "Las etapas que adjudican por renglones cuentan hoy solo al cierre total: refinamiento pendiente declarado.",
      "Binario por etapa: 0 o 100% de sus kilómetros.",
      "Depende de los portales de contratación, normativa y kilometraje; una descarga exitosa no garantiza que todos reflejen el mismo estado administrativo.",
      "El porcentaje mide adjudicación formal del plan seleccionado. No acredita firma de todos los contratos, toma de posesión, obras ejecutadas, calidad vial ni operación efectiva de todos los tramos.",
    ],
    faltantes: "Con los portales caídos, cae al valor de respaldo documentado con fecha; agotado eso, se mantiene el último valor disponible y los pesos se renormalizan.",
    revisiones: "Los kilómetros por etapa se refrescan de la página oficial en cada actualización, salvo los de una etapa verificada a mano, que mandan sobre la página; para las adjudicaciones manda la fecha del Boletín Oficial.",
    cambios: [
      { fecha: "2026-05", cambio: "Versión inicial como carga manual." },
      { fecha: "2026-07-02", cambio: "Automatizado: estado por CONTRAT.AR y kilometraje por la página oficial de la Red, en km." },
      { fecha: "2026-07-03", cambio: "Serie escalonada por hitos fechados. Puntaje interpolado entre anclas." },
      { fecha: "2026-08-25", cambio: "Una etapa cuenta como adjudicada si CONTRAT.AR lo declara o si hay una resolución publicada que adjudique su proceso. CONTRAT.AR se queda viejo: al 25 de agosto de 2026 mostraba «Disponible Para Adjudicar» la Etapa II-B, adjudicada por Resolución 1149/2026 el 28 de julio, y la Etapa III, adjudicada por Resolución 1379/2026 el 24 de agosto. El indicador pasa de 28,7% a 100%. La tarjeta publica el inventario por etapa con los km, la fuente del estado y la resolución que lo respalda.", adr: "0244" },
      { fecha: "2026-08-29", cambio: "El valor de respaldo escrito a mano dejó de tener prioridad sobre el último valor que sí salió de la fuente. Con CONTRAT.AR caído, la tarjeta publicaba 28,7% —la foto del 2 de julio, con dos etapas sin adjudicar— teniendo el 100% en el cache de la noche anterior. Una fuente caída ahora envejece el número, no lo hace retroceder. El respaldo se actualizó a 100% con las cuatro resoluciones.", adr: "0269" },
      { fecha: "2026-10-10", cambio: "El estado de cada etapa pasa a salir de las resoluciones del Boletín Oficial registradas, y CONTRAT.AR queda como detector de procesos nuevos que no frena el indicador. Desde los servidores de la publicación el portal no respondía en 15 de 33 noches y la tarjeta quedaba desactualizada. No cambia lo que mide ni su valor." },
      { fecha: "2026-10-24", cambio: "Se explicita que el indicador mide la adjudicación formal de las etapas licitadas y se corrige la ficha, que todavía describía la regla anterior (CONTRAT.AR ya no cuenta como adjudicación desde el 10 de octubre). Se agrega la toma de posesión comprobada como reserva: 7.885 de 9.133 km. No cambia el valor.", adr: "0361" },
      { fecha: "2026-10-26", cambio: "Se corrigen los km de la Etapa III: 3.920,21, no 3.962,49. Desde octubre la página oficial da 371,37 km para el tramo Cuyo, que es la Ruta 7 de punta a punta con los 42,28 km entre Palmira y la Ruta 40 que no se concesionan; lo concesionado son 329,09 km. Los km verificados a mano mandan sobre la página. El plan queda en 9.091 km y la posesión comprobada en 7.843 (86,3%, igual que antes). No cambia el valor.", adr: "0361" },
      { fecha: "2026-10-28", cambio: "Corredores Viales sale de la cartera de privatizaciones, así que las adjudicaciones de la Red Federal de Concesiones dejan de contarse dos veces dentro de la dimensión: cuentan sólo acá. No cambia el valor de este indicador.", adr: "0407" },
      { fecha: "2026-12-18", cambio: "Con las cuatro etapas adjudicadas, el indicador ya no se marca desactualizado cuando CONTRAT.AR no responde: no queda ninguna adjudicación por venir y la fecha de la última resolución (24 de agosto de 2026) sólo envejece. Con alguna etapa sin adjudicar sigue valiendo el tope de 110 días. No cambia el valor.", adr: "0449" },
    ],
  },

  asistencia_directa: {
    tipo: "indicador",
    id: "asistencia_directa",
    cinturon: "gestion",
    rezago: "Ninguno: el hito tiene la fecha de su publicación en el Boletín Oficial. Una norma posterior que restituyera intermediarios se incorpora por revisión, con su fecha.",
    fuente: {
      organismo: "Boletín Oficial — Resolución 84/2024 del Ministerio de Capital Humano; contexto: Secretaría de Hacienda — Presupuesto Abierto",
      operacion: "Hito de desintermediación de los planes sociales: 100 desde el cese de las unidades de gestión y de certificación del Potenciar Trabajo, 0 antes",
      url: "https://www.boletinoficial.gob.ar/detalleAviso/primera/305588/20240410",
      acceso: "Semiautomático: la norma y su fecha se asientan en el código del colector (verificadas en el Boletín Oficial); el colector evalúa el hito en cada corrida. El porcentaje del gasto clasificado como ayudas a personas se lee de la API de Presupuesto Abierto y se muestra como contexto, sin puntuar.",
    },
    transformaciones: [
      "Vale 100 desde el 10 de abril de 2024, cuando el artículo 6 de la Resolución 84/2024 dispuso «el cese de las actividades de las Unidades de Gestión y de las Unidades de Certificación» del Potenciar Trabajo, para implementar los programas que lo reemplazan «de manera directa y transparente, eliminando la intermediación». Antes de esa fecha vale 0.",
      "La serie mensual se reconstruye desde diciembre de 2023 con la misma regla, evaluada al cierre de cada mes: abril de 2024 ya vale 100.",
      "Como contexto, el detalle informa la proporción del devengado de Volver al Trabajo y Acompañamiento Social clasificada como ayudas a personas (partida 5.1.4). No puntúa: ya era 98,3% en el Potenciar Trabajo de 2023.",
    ],
    anclas: {
      bandas: [
        { banda: "> 95", puntaje: 100 },
        { banda: "85 – 95", puntaje: 85 },
        { banda: "60 – 85", puntaje: 65 },
        { banda: "30 – 60", puntaje: 40 },
        { banda: "≤ 30", puntaje: 10 },
      ],
      puntos: [[30, 10], [45, 40], [72.5, 65], [90, 85], [95, 100]],
      unidadCorta: "de 100",
    },
    limitaciones: [
      "Es un hecho binario: el valor sólo puede ser 0 o 100, así que las bandas se usan en sus extremos (100 puntúa 100; 0 puntúa 10, como cualquier promesa sin cumplir).",
      "Mide el acto que sacó a los intermediarios del circuito formal, no un resultado: no acredita cómo se paga cada prestación, ni que no quede intermediación informal, ni el efecto sobre los titulares.",
      "Desintermediar y recortar son promesas distintas: el indicador no dice nada sobre el monto de las prestaciones ni sobre la cantidad de titulares, que en Volver al Trabajo se están reduciendo.",
      "Una norma que restituyera intermediarios no se detecta sola: se incorpora por revisión.",
    ],
    faltantes: "No depende de ninguna consulta en línea para su valor. Si falla la API de Presupuesto Abierto, sólo falta el dato de contexto.",
    revisiones: "El hito se revisa si aparece una norma posterior sobre el circuito de pago o certificación de los programas sucesores.",
    cambios: [
      { fecha: "2026-05", cambio: "Versión inicial como carga manual (porcentaje de beneficiarios que cobra directo)." },
      { fecha: "2026-07-02", cambio: "Pasa a la tasa real contra la ejecución presupuestaria, con línea de base 2023 verificada." },
      { fecha: "2026-09-08", cambio: "Se distingue devengado de pagado y se acota el universo a las dos actividades. Se retiran inferencias de ausencia de intermediación y la afirmación de una base 2023 mayoritariamente intermediada: la API confirma 98,312% en 5.1.4. No cambia la fórmula ni el 100% actual.", adr: "0296" },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Asistencia directa (TDPS)» a «Asistencia directa». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-10-24", cambio: "La unidad de la tarjeta pasa de «% del gasto social sin intermediación» a «% de transferencias presupuestarias clasificadas como ayudas a personas», que es lo que la fórmula calcula. No cambia el cálculo.", adr: "0361" },
      { fecha: "2026-10-24", cambio: "Pasa a medir el hito que eliminó la intermediación: el cese de las unidades de gestión y de certificación del Potenciar Trabajo por la Resolución 84/2024 (10 de abril de 2024). Vale 100 desde entonces y 0 antes. El rótulo pasa a «Planes sin intermediarios». La medida anterior, el porcentaje del gasto clasificado como ayudas a personas, ya marcaba 98,3% en 2023 y puntuaba 100 por algo que estaba hecho antes del mandato; queda como contexto. El valor de hoy no cambia; la serie histórica sí: de diciembre de 2023 a marzo de 2024 pasa de alrededor de 98 a 0.", adr: "0362" },
    ],
  },

  protocolo_antipiquetes: {
    tipo: "indicador",
    id: "protocolo_antipiquetes",
    cinturon: "gestion",
    rezago: "Hasta un año: los anclajes públicos de la fuente son por año cerrado.",
    fuente: {
      organismo: "Diagnóstico Político (consultora privada; relevamiento diario de cortes sobre más de cien medios desde 2009; sus informes mensuales detallados son por suscripción)",
      operacion: "Reducción porcentual de los cortes por manifestación en la Ciudad de Buenos Aires contra 2023, con anclajes públicos: 2023 aproximadamente 931 (estimado), 2024 440 y 2025 240.",
      url: "https://diagnosticopolitico.com.ar/insights",
      acceso: "Semiautomático: la consultora publica el cierre de cada año en enero, por prensa. Cada noche un detector busca en Google Noticias las notas que la citan junto con piquetes y avisa cuando aparece un cierre posterior al último cargado; una persona carga entonces en el registro curado el anclaje anual con su fuente pública.",
    },
    transformaciones: [
      "Reducción = (1 − cortes en la Ciudad del último año cerrado / cortes en la Ciudad en 2023) × 100.",
      "La base 2023 se estima como el total nacional de 2023 por la participación porteña publicada (11,3 %), redondeada a 931. La participación publicada ya está redondeada: 931 no es un conteo original exacto, y el redondeo mueve la reducción de 2025 en una décima hacia cada lado.",
      "Los totales nacionales de cada año, de la misma consultora y con la misma definición de corte, quedan en el registro como contexto y no puntúan.",
    ],
    anclas: {
      bandas: [
        { banda: "> 75", puntaje: 100 },
        { banda: "50 – 75", puntaje: 85 },
        { banda: "25 – 50", puntaje: 65 },
        { banda: "0 – 25", puntaje: 40 },
        { banda: "≤ 0", puntaje: 10 },
      ],
      puntos: [[0, 10], [12.5, 40], [37.5, 65], [62.5, 85], [75, 100]],
      unidadCorta: "% de reducción",
    },
    dobleUso: "El seguimiento interno de eventos de protesta en la Ciudad de Buenos Aires (base internacional de conflictos Armed Conflict Location & Event Data) complementa el de cortes. Sus universos difieren: la comparación no identifica una conversión de los mismos eventos o actores en marchas sin corte.",
    limitaciones: [
      "Fuente privada: Diagnóstico Político es una consultora, no un organismo público, y no publica microdatos abiertos; sus informes mensuales detallados son por suscripción. Los anclajes se reconstruyen de las cifras anuales que la consultora difunde y que replica la prensa.",
      "Al 28 de octubre de 2026 la página de monitoreos de la consultora no responde (antes, el 8 de septiembre, redirigía a una página de cuenta suspendida). Los anclajes 2023–2025 se corroboran en La Nación y Chequeado, que citan el mismo relevamiento; no son dos mediciones independientes. La tarjeta advierte cuando el detector no puede verificar nuevas publicaciones.",
      "Mide la Ciudad de Buenos Aires, no todo el país: el protocolo es de las fuerzas federales y rige en todo el territorio nacional, y la Ciudad fue una parte menor de los cortes de 2023. Los totales nacionales de la misma consultora quedan registrados como contexto.",
      "La reducción observada no identifica el efecto causal del protocolo ni demuestra ausencia de protesta o mejoras en el ejercicio de derechos. También cambiaron la política social, los actores y las modalidades de movilización.",
      "Mide los cortes observados, no la aplicación del protocolo: no hay una serie pública de cuántas veces se aplicó. La vigencia del protocolo es un hecho aparte, que se registra en el estado judicial de abajo.",
      "Granularidad anual: el valor se arrastra todo el año hasta el anclaje siguiente.",
      "Estado judicial, verificado el 28 de octubre de 2026: el protocolo es la Resolución 943/2023 del Ministerio de Seguridad. En diciembre de 2025 un juez federal de primera instancia lo declaró nulo; el Gobierno apeló con efecto suspensivo, así que siguió aplicándose. El 31 de marzo de 2026 la Sala III de la Cámara en lo Contencioso Administrativo Federal revocó esa nulidad y declaró legítima la resolución. En mayo de 2026 la misma Sala concedió en parte el recurso extraordinario del Centro de Estudios Legales y Sociales, que llevó el caso a la Corte Suprema; la Corte todavía no se pronunció. El protocolo está vigente.",
      "Las bandas son una convención declarada —cuartos redondos de la reducción contra 2023, con el cero como piso— fijada mirando la caída de la Ciudad en 2024 y 2025.",
      "El registro histórico oficial de cortes del Gobierno de la Ciudad está fuera de servicio; el monitoreo propio de alertas de transporte acumula la serie que permitirá automatizar el dato.",
    ],
    faltantes: "Cae al valor de respaldo documentado; agotado eso, se mantiene el último valor disponible y los pesos se renormalizan.",
    revisiones: "El registro se actualiza cuando la fuente publica el año nuevo (con aviso automático del detector).",
    cambios: [
      { fecha: "2026-10-28", cambio: "Vuelve a la Ciudad de Buenos Aires, que era lo decidido: se deja sin efecto el paso al total nacional del mismo día. Las bandas y la regla del año cerrado no cambian. El valor vuelve de 52,7% (país, 2025) a 74,2% (Ciudad, 2025) y la serie, de 27,2/52,7 a 52,7/74,2. La ficha declara que la fuente es una consultora privada y actualiza el estado judicial del protocolo: la Cámara revocó la nulidad en marzo de 2026 y el caso espera a la Corte Suprema.", adr: "0408" },
      { fecha: "2026-10-28", cambio: "Pasa de la Ciudad de Buenos Aires al total nacional de cortes de Diagnóstico Político, con la misma definición de corte y la misma base 2023. El protocolo es de las fuerzas federales y la Ciudad era un 11% del universo, con una base 2023 estimada desde una participación redondeada; el total nacional es un conteo publicado con historia desde 2014. Las bandas no se mueven y se declaran como convención. El valor pasa de 74,2% (Ciudad, 2025) a 52,7% (país, 2025) y la serie, de 52,7/74,2 a 27,2/52,7.", adr: "0405" },
      { fecha: "2026-10-28", cambio: "La serie histórica deja de aplicar el total de un año desde enero de ese mismo año: cada mes usa el último año cerrado (el de 2024 entra en enero de 2025, el de 2025 en enero de 2026) y arranca en 2025-01. La tarjeta no cambia.", adr: "0395" },
      { fecha: "2026-10-26", cambio: "El rótulo pasa a «Reducción de cortes de calle en la Ciudad», con la unidad «% menos que en 2023»; la tarjeta dice que el dato es del año 2025 y que el protocolo está vigente (la Cámara revocó la nulidad). No cambia el cálculo.", adr: "0366" },
      { fecha: "2026-05", cambio: "Versión inicial como carga manual (55%, la foto 2024)." },
      { fecha: "2026-07-02", cambio: "Se crea el monitoreo propio de alertas de transporte como futura fuente automática." },
      { fecha: "2026-07-03", cambio: "Automatizado con los anclajes anuales públicos de Diagnóstico Político; la corrección del año cerrado 2025 llevó el valor de 55% a 74,2%." },
      { fecha: "2026-09-08", cambio: "Se explicita que la base 2023 es estimada y se muestra una advertencia cuando el detector no logra comprobar nuevas publicaciones; se retira la inferencia de que los mismos eventos se reconvirtieron en marchas sin corte.", adr: "0294" },
      { fecha: "2026-10-24", cambio: "La unidad de la tarjeta aclara que son cortes en la Ciudad de Buenos Aires y que no mide la aplicación del protocolo. La edición mensual rehecha fechaba el dato en el mes publicado; vuelve a fecharlo en el año del anclaje (2025).", adr: "0361" },
    ],
  },

  libertad_opcion_salud: {
    tipo: "indicador",
    id: "libertad_opcion_salud",
    cinturon: "gestion",
    rezago: "Las fechas de numerador y denominador se publican por separado. Se usa el último Registro Nacional de Entidades de Medicina Prepaga (RNEMP) disponible que no sea posterior al mes del Registro Nacional de Agentes del Seguro de Salud (RNAS); si se arrastra un denominador, la razón combina fechas distintas.",
    fuente: {
      organismo: "Boletín Oficial · Superintendencia de Servicios de Salud · Agencia de Recaudación y Control Aduanero (ARCA)",
      operacion: "Avance de la libre elección de cobertura por cinco hitos fechados: cuatro normativos y operativos (Boletín Oficial, ARCA) y el funcionamiento verificado en los padrones de la Superintendencia (beneficiarios por Agente del Seguro de Salud y usuarios de entidades de medicina prepaga)",
      serie: "Planillas anuales oficiales de evolución de beneficiarios y usuarios (columnas mensuales)",
      url: "https://www.argentina.gob.ar/sssalud/estadisticas",
      acceso: "Automático: descubre las planillas referenciadas por el portal oficial, incluidas versiones con fecha en el nombre. Las referencias inactivas cuyo archivo público responde se identifican expresamente. Las prepagas inscriptas como Agentes del Seguro se identifican por su rango de código de registro (canal creado por el decreto de necesidad y urgencia 70/2023).",
    },
    transformaciones: [
      "Avance = suma de los hitos cumplidos: marco normativo que habilita elegir entre obras sociales y prepagas (decreto de necesidad y urgencia 70/2023, rige desde el 29 de diciembre de 2023, 25 %) · fin de la permanencia obligatoria inicial (Decreto 170/2024, desde el 1 de marzo de 2024, 20 %) · derivación directa de aportes a las prepagas inscriptas como agentes del seguro (Resolución 3284/2024 de la Superintendencia, desde el 1 de diciembre de 2024, 20 %) · trámite de opción de cambio en línea (4 de diciembre de 2024, 20 %) · funcionamiento efectivo y verificable (15 %).",
      "Regla del último hito, fijada antes de puntuar: se cumple desde el primer mes, no anterior a la derivación directa, en que el padrón de la Superintendencia muestra al menos 10 % de los usuarios de prepagas con aportes derivados directo. Se cumplió en enero de 2025 (24,5 %).",
      "Contexto, no puntúa: el porcentaje de usuarios de prepagas con aportes derivados directo (beneficiarios derivados a prepagas inscriptas / usuarios totales de prepagas), que la tarjeta sigue mostrando con su total y su mes.",
      "La serie mensual se evalúa al cierre de cada mes con la misma regla que la tarjeta.",
    ],
    anclas: {
      bandas: [
        { banda: "> 95", puntaje: 100 },
        { banda: "75 – 95", puntaje: 85 },
        { banda: "55 – 75", puntaje: 65 },
        { banda: "35 – 55", puntaje: 40 },
        { banda: "≤ 35", puntaje: 10 },
      ],
      puntos: [[35, 10], [45, 40], [65, 65], [85, 85], [95, 100]],
      unidadCorta: "de avance (hitos)",
    },
    limitaciones: [
      "Numerador y denominador salen de registros distintos con rezagos distintos, declarado en el dato.",
      "Mide la implementación de la libre elección, no cuántas personas la ejercen ni la calidad de la cobertura. Con los cinco hitos cumplidos el puntaje queda en 100 y no se mueve: es una promesa cumplida.",
      "Los pesos de los hitos son una propuesta metodológica (de la auditoría de CiGob), no valores normativos.",
      "El contador histórico de traspasos del sitio oficial sigue fuera de servicio; este indicador lo reemplaza con otra semántica.",
      "No mide cuántos se cambiaron de obra social o de prepaga: esa serie no se publica. Con los padrones por entidad sólo se puede acotar: entre junio de 2025 y junio de 2026, al menos un 5,6% de los beneficiarios de agentes del seguro (sin el Instituto Nacional de Servicios Sociales para Jubilados y Pensionados, PAMI) terminó en un agente distinto. Es una cota anual que mezcla cambios de agente con altas y bajas por empleo y jubilación, y en mensual el ruido del padrón es del tamaño de la señal.",
    ],
    faltantes: "Si falla el archivo referenciado, se conserva el último resultado con su fecha y marcado como desactualizado. No se vuelve silenciosamente al nombre viejo. Sin resultado previo, el componente queda fuera y los pesos de la dimensión se renormalizan.",
    revisiones: "Las planillas anuales se releen completas en cada actualización (la fuente puede revisar meses hacia atrás).",
    cambios: [
      { fecha: "2026-10-26", cambio: "A propuesta de la auditoría de CiGob pasa a «Implementación de la libre elección de cobertura de salud»: mide la implementación por cinco hitos (25/20/20/20/15) en lugar del porcentaje de usuarios con derivación directa, que depende de decisiones individuales y queda como dato de contexto. El puntaje pasa de 55,2 a 100.", adr: "0371" },
      { fecha: "2026-05", cambio: "Versión inicial como carga manual: la fuente en línea estaba bloqueada." },
      { fecha: "2026-07-02", cambio: "Automatizado con los padrones oficiales de beneficiarios y usuarios." },
      { fecha: "2026-09-08", cambio: "Descubrimiento de archivos vigentes en el portal y fechas explícitas de ambos registros; recupera junio de 2026." },
      { fecha: "2026-10-24", cambio: "La tarjeta muestra el total sobre el que se calcula el porcentaje (usuarios de prepagas) y el mes del dato; se retira un texto que seguía citando el dato de marzo. Se agrega como limitación la cota de cambios de agente que permiten los padrones. No cambia el cálculo.", adr: "0361" },
    ],
  },

  // (alertas_manifestacion y protestas_caba no tienen ficha: quedaron fuera
  // del tablero de gestión en jul-2026 — el tablero solo muestra lo que
  // integra las dimensiones del índice; ambos se siguen relevando como
  // seguimiento interno, igual que los ocultos de macro/política/espíritu.)

  // ═══════════════════════════════════════════════════════════════════════
  // Impacto social — componentes base-100 del ITCIS (100 = promedio 4º trimestre de 2023)
  // ═══════════════════════════════════════════════════════════════════════
  brecha_salario_cbt: {
    tipo: "indicador",
    id: "brecha_salario_cbt",
    cinturon: "vida_cotidiana",
    rezago: "El salario formal (remuneración imponible promedio de los trabajadores estables, RIPTE) corre un mes detrás de la canasta: el par común queda unos 2 meses atrás del calendario.",
    fuente: {
      organismo: "Secretaría de Trabajo (remuneración imponible promedio de los trabajadores estables, RIPTE) + Instituto Nacional de Estadística y Censos (INDEC: Canasta Básica Total)",
      operacion: "RIPTE — remuneración imponible promedio de los trabajadores estables ÷ Canasta Básica Total por adulto equivalente",
      serie: "RIPTE (planilla oficial mensual) + Canasta Básica Total por adulto equivalente, GBA (Catálogo API-INDEC)",
      url: "https://www.argentina.gob.ar/trabajo/seguridadsocial/ripte",
      acceso: "Automático: descarga de la planilla oficial del RIPTE y API del propio INDEC para la canasta (si no responde, la copia de datos.gob.ar); el cociente se calcula alineando por mes común.",
    },
    transformaciones: [
      "Canastas cubiertas = salario formal promedio ÷ canasta básica total del mismo mes.",
      "Componente del índice: el cociente rebaseado a 100 = promedio del 4º trimestre de 2023 (más canastas = mejora).",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de ingresos (su peso vigente está en la composición del índice, arriba).",
      "El índice de impacto social promedia sus componentes base-100 por dimensión: por encima de 100, la brecha acumula mejora contra el arranque del mandato.",
    ],
    limitaciones: [
      "El RIPTE cubre solo asalariados formales estables: deja afuera a informales y cuentapropistas; la canasta es por adulto equivalente.",
      "El RIPTE mide remuneración imponible, con tope y sin conceptos no remunerativos: no es ingreso de bolsillo. La CBT corresponde al Gran Buenos Aires. El cociente expresa canastas por adulto equivalente, no canastas familiares ni capacidad de compra observada de todos los hogares.",
      "El peso del componente en el índice es una discusión abierta declarada del diseño.",
      "Efecto base auditado: parte de la mejora contra el 4º trimestre de 2023 es rebote de la devaluación de diciembre.",
    ],
    faltantes: "Si una fuente falla, se mantiene el último valor publicado (marcado como desactualizado); si el componente no calcula, los pesos del índice se renormalizan.",
    revisiones: "Cada actualización re-descarga las series completas y adopta las revisiones de las fuentes; con canasta fresca sin salario, el par se declara provisorio.",
    cambios: [
      { fecha: "2026-11-02", cambio: "La canasta básica total pasa a leerse de la API del propio INDEC en lugar de la copia de datos.gob.ar, que llegaba un mes tarde. Es la misma serie; como el cociente se alinea por mes común con el salario, el indicador avanza cuando lo hace el salario.", adr: "0418" },
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Ingresos» junto a la pobreza. Su peso interno pasa de 46,48% a 64,69% porque la dimensión es más chica; su peso en el índice no cambia (13,04%).", adr: "0373" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social base-100 como rebase directo del cociente, con 22,75% de peso efectivo." },
      { fecha: "2026-07-04", cambio: "Alineación estricta por mes común: antes podía mezclar el salario de un mes con la canasta de otro. Además queda como única medición del ratio ingresos/comida del índice." },
    ],
  },

  ipc_alimentos: {
    tipo: "indicador",
    id: "ipc_alimentos",
    cinturon: "vida_cotidiana",
    rezago: "El índice de precios al consumidor (IPC) se publica a mediados del mes siguiente.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "IPC — Alimentos y bebidas no alcohólicas, nivel nacional; el componente lo compara contra el IPC general",
      serie: "Catálogo API-INDEC · IPC nacional, división «Alimentos y bebidas no alcohólicas» (01) y nivel general (0), índices base diciembre 2016",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-31",
      acceso: "Automático: API del propio INDEC (Catálogo API-INDEC), con token. Si no responde, la copia de la API de series de tiempo de datos.gob.ar, que llega un mes más tarde.",
    },
    transformaciones: [
      "La tarjeta muestra cuánto más subieron los alimentos que el IPC general desde el 4º trimestre de 2023, en %: 0 = subieron lo mismo; positivo = la comida está más cara en relación con el resto de los precios; negativo = subió menos. Es la misma cuenta que puntúa, expresada al revés. Al lado va la inflación de alimentos del mes.",
      "El componente del índice mide el encarecimiento RELATIVO de la comida: el nivel de alimentos contra el nivel general de precios, rebaseado a 100 = 4º trimestre de 2023. Por encima de 100, la comida sube menos que el resto de los precios.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de presión de precios.",
      "La comparación contra el IPC general evita contar dos veces el ratio salario/comida, que ya mide la brecha con la canasta.",
    ],
    limitaciones: [
      "La métrica anterior (alimentos contra salario) correlacionaba casi uno a uno con la brecha de la canasta: un tercio del índice contaba dos veces lo mismo. Se corrigió con el rediseño relativo al IPC general.",
      "Leve estacionalidad de la canasta alimentaria aceptada sin corrección, auditada y declarada.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, los pesos del índice se renormalizan.",
    revisiones: "La API sirve la serie revisada; la base del 4º trimestre de 2023 se recalcula dinámicamente de la propia serie.",
    cambios: [
      { fecha: "2026-11-27", cambio: "Si la API de datos.gob.ar se atrasa, el último mes sale de la planilla original del INDEC, como ya pasaba con el IPC general: septiembre de 2026 había entrado tres semanas después de que el INDEC lo publicara.", adr: "0443" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social base-100 (entonces como nivel contra el salario)." },
      { fecha: "2026-07-04", cambio: "Rediseño: nivel contra el IPC general, eliminando el doble conteo con la brecha salario/canasta." },
      { fecha: "2026-11-15", cambio: "A pedido de la dirección, la tarjeta muestra el porcentaje que subió la comida por encima del IPC general desde fines de 2023 —el mismo cálculo que define el color— en lugar de la inflación de alimentos del mes, que pasa a acompañarla. Antes la tarjeta mostraba un 2 % mensual y el color salía de otra cuenta. El puntaje no cambia.", adr: "0430" },
      { fecha: "2026-11-02", cambio: "Los dos índices pasan a leerse de la API del propio INDEC en lugar de la copia de datos.gob.ar. El IPC de alimentos llegaba un mes tarde y, como el cociente sólo se calcula con los dos índices del mismo mes, el indicador quedaba un mes atrás aunque el IPC general ya estuviera publicado. Son las mismas series.", adr: "0418" },
    ],
  },

  mora_familias: {
    tipo: "indicador",
    id: "mora_familias",
    cinturon: "vida_cotidiana",
    rezago: "El anexo del Informe sobre Bancos se publica con unos 2 meses de rezago.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "Anexo del Informe sobre Bancos — planilla de calidad de cartera, sección Familias: ratio de irregularidad y saldos de préstamos personales y tarjetas",
      serie: "informe-bancos-anexo.xlsx, hoja de calidad de cartera por líneas",
      url: "https://www.bcra.gob.ar/publicaciones-e-investigaciones/informe-sobre-bancos/",
      acceso: "Automático: lectura de la planilla oficial; el titular es el último punto de la serie mensual.",
    },
    transformaciones: [
      "Mora ponderada: el ratio de irregularidad de préstamos personales y el de tarjetas de crédito se combinan según el saldo de cada línea.",
      "En el índice de impacto social puntúa contra cortes fijos, no contra el 4º trimestre de 2023, cuando casi no había crédito y la mora era baja por eso: hasta 5% es verde, hasta 8% amarillo, hasta 12% naranja y por encima, rojo. Los cortes salen de países comparables con crédito de consumo (en Chile, México, Colombia, Perú y Uruguay no pasa de 5,5%; el récord de Brasil es 8,1%) y de la Argentina con crédito de 2011 a 2019 (2% a 4%). Entre cortes el componente se interpola en línea recta.",
      "Sin piso de recorte, igual que el resto de los componentes: el deterioro no se maquilla.",
    ],
    incidenciaTexto: [
      "Es el componente principal de la dimensión de vulnerabilidad financiera, que comparte con la carga del servicio de deuda.",
      "Acompañaba al endeudamiento de consumo al 50% cada uno. El endeudamiento dejó de integrar el índice porque leía el crecimiento de la deuda real como mayor acceso al crédito, y con la morosidad multiplicada por más de cinco en el mismo período esa lectura compensaba justo la señal que la dimensión existe para dar.",
    ],
    limitaciones: [
      "Las definiciones de mora no son idénticas entre países: la Argentina cuenta las situaciones 3 a 6 (más de 90 días), como Brasil, Chile y México; Colombia cuenta más de 30 días y Uruguay más de 60.",
      "Cubre el crédito bancario regulado: no ve el endeudamiento no bancario (fintech, cadenas de consumo, prestamistas informales), donde el estrés suele ser mayor.",
      "El corte es la cartera consolidada del sistema, con el rezago de la planilla oficial.",
    ],
    faltantes: "Si la planilla no está disponible, la serie conserva sus puntos previos y el titular queda en el último mes publicado. Si faltara sólo la mora, la dimensión renormaliza temporalmente sobre la carga del servicio de deuda.",
    revisiones: "La planilla oficial se relee completa en cada actualización y adopta las revisiones del BCRA.",
    cambios: [
      { fecha: "2026-11-04", cambio: "Deja de compararse contra el 4º trimestre de 2023, cuando casi no había crédito y la mora era baja por eso, y pasa a cortes fijos de países comparables: hasta 5% verde, hasta 8% amarillo, hasta 12% naranja y por encima rojo. Con el 14,61% de agosto de 2026 sigue en rojo, pero el componente pasa de 17,1 a 78,4: antes se leía como una mora siete veces la de la base, ahora como una mora 2,6 puntos por encima del corte del rojo.", adr: "0425" },
      { fecha: "2026-07-15", cambio: "Entra al índice de impacto social como indicador propio: hasta ahora la mora vivía adentro del componente de endeudamiento (deuda real × mora); separarla hace legible cada señal — acceso al crédito por un lado, estrés de pago por el otro — sin cambiar la información que el índice procesa." },
      { fecha: "2026-08-21", cambio: "Conserva 70% de vulnerabilidad al incorporarse la carga del servicio de deuda como señal previa al incumplimiento.", adr: "0231" },
      { fecha: "2026-09-08", cambio: "Se corrige el enlace del anexo: el archivo anterior respondía HTTP 200 con datos atrasados. Se conserva la ponderación por saldo y se incorpora junio de 2026.", adr: "0272" },
    ],
  },

  icg_utdt: {
    tipo: "indicador",
    id: "icg_utdt",
    cinturon: "vida_cotidiana",
    rezago: "El dato se fecha el 1 de cada mes y la Universidad Torcuato Di Tella (UTDT) lo publica unas tres o cuatro semanas después: normalmente llega con unos 25 a 30 días de rezago (el dato de octubre ya estaba publicado el 28 de ese mes).",
    fuente: {
      organismo: "UTDT",
      operacion: "Universidad Torcuato Di Tella — Índice de Confianza en el Gobierno (encuesta mensual)",
      serie: "Índice de Confianza en el Gobierno (ICG): promedio de cinco atributos del Gobierno nacional, escala 0 a 5, desde noviembre de 2001",
      url: "https://www.utdt.edu/ver_contenido.php?id_contenido=1439&id_item_menu=2964",
      acceso: "Automático: lectura de la planilla histórica que publica la universidad.",
    },
    transformaciones: [
      "Toma el índice general de confianza, que promedia imagen del Gobierno, eficiencia en el gasto, honestidad, capacidad para resolver los problemas del país y si gobierna pensando en el interés general.",
      "En el índice de impacto social se rebasa al promedio del 4º trimestre de 2023, como el resto de los componentes, y no se invierte: más confianza da mejor puntaje.",
    ],
    incidenciaTexto: [
      "Es el único componente activo de la dimensión de confianza y percepción; comparte la dimensión con el sentimiento digital, suspendido desde agosto de 2026, y mientras siga suspendido se lleva la dimensión entera.",
      "El promedio de la base mezcla dos gobiernos: octubre y noviembre de 2023 rondaban 1,2 a 1,4 y diciembre, ya con el nuevo Gobierno, 2,86. Pasa lo mismo con todos los componentes rebaseados al 4º trimestre de 2023.",
    ],
    limitaciones: [
      "Mide percepción, no condiciones materiales: es la única opinión dentro de un índice hecho de hechos, y por eso pesa poco.",
      "Se mueve parecido a la confianza del consumidor de la misma universidad, que es la referencia externa del índice de impacto social: en cambios mensuales correlacionan 0,78 desde diciembre de 2023, así que esa validación queda en parte contaminada.",
      "Es una encuesta con muestra de alrededor de mil casos: sus movimientos de una décima pueden ser ruido.",
    ],
    faltantes: "Si la universidad no publica un mes, la tarjeta conserva el último dato y la frescura avisa a los 90 días. Si faltara, la dimensión queda sin componentes y su peso se reparte entre las otras cinco.",
    revisiones: "Cada planilla nueva reemplaza la serie completa; la universidad no suele revisar meses anteriores.",
    cambios: [
      { fecha: "2026-10-07", cambio: "Entra al índice de impacto social como componente de la dimensión de confianza y percepción, que estaba vacía desde agosto. Hasta ahora la serie se usaba sólo para validar el índice político; deja de hacerlo porque una estadística que integra un índice no puede validar otro. Con los datos de septiembre (1,937) el componente vale 105,8 y el índice de impacto social pasa de 92,5 a cerca de 93,6.", adr: "0345" },
    ],
  },

  carga_servicio_deuda_hogares: {
    tipo: "indicador",
    id: "carga_servicio_deuda_hogares",
    cinturon: "vida_cotidiana",
    rezago: "La serie es mensual, pero el Banco Central de la República Argentina (BCRA) la publica por lotes con el Informe de Estabilidad Financiera semestral.",
    fuente: {
      organismo: "Banco Central de la República Argentina (BCRA)",
      operacion: "Informe de Estabilidad Financiera — estimación de la carga mensual de los servicios de deuda de las familias",
      serie: "Carga del servicio de deuda sobre masa salarial registrada",
      url: "https://www.bcra.gob.ar/publicaciones/informe-de-estabilidad-financiera-primer-semestre-2026/",
      acceso: "Automático: lectura de la planilla oficial de series del informe.",
    },
    transformaciones: [
      "Toma la carga de capital e intereses sobre la masa salarial registrada de los sectores público y privado.",
      "El BCRA usa promedios de tres meses tanto para la carga como para la masa salarial.",
      "En el índice de impacto social puntúa contra cortes fijos, no contra el 4º trimestre de 2023, cuando casi no había crédito: hasta 15% es verde, hasta 20% amarillo, hasta 30% naranja y por encima, rojo. 20% es el mínimo reciente de Brasil y 30% el umbral de sobreendeudamiento de la literatura, casi el récord brasileño (29,7%). Entre cortes el componente se interpola en línea recta.",
    ],
    incidenciaTexto: [
      "Es el componente secundario de vulnerabilidad financiera; la mora conserva el mayor peso porque es directa, mensual y más fresca.",
      "La correlación en niveles con la mora es alta porque ambas reflejan la misma crisis, pero baja mucho al mirar los cambios mensuales: la carga anticipa presión y la mora confirma incumplimiento.",
    ],
    limitaciones: [
      "El denominador cubre masa salarial registrada: no representa directamente a hogares informales o sin ingresos salariales.",
      "Es una estimación de carga agregada; no muestra cómo se distribuye entre hogares ni cuántos concentran el esfuerzo.",
      "La publicación semestral introduce más rezago que la mora aunque los puntos internos sean mensuales.",
      "Los cortes se apoyan en referencias que usan otro denominador —el ingreso disponible y no la masa salarial registrada, que es más chica—, así que contra ellas la vara argentina es más exigente. No se consiguió la serie argentina previa a 2023 para calibrarlos contra la propia historia.",
    ],
    faltantes: "Si una edición del informe no está disponible, la serie conserva sus puntos previos. Si faltara este componente, vulnerabilidad renormaliza temporalmente sobre la mora.",
    revisiones: "Cada nueva planilla reemplaza el histórico completo y puede revisar meses anteriores.",
    cambios: [
      { fecha: "2026-11-04", cambio: "Deja de compararse contra el 4º trimestre de 2023, cuando casi no había crédito, y pasa a cortes fijos: hasta 15% verde, hasta 20% amarillo, hasta 30% naranja y por encima rojo. Con el 24,1% de abril de 2026 pasa de rojo a naranja: el componente sube de 42,3 a 90,9.", adr: "0425" },
      { fecha: "2026-08-21", cambio: "Incorporado como señal previa al incumplimiento con 30% de vulnerabilidad; la mora conserva 70%." },
    ],
  },

  alquiler_real: {
    tipo: "indicador",
    id: "alquiler_real",
    cinturon: "vida_cotidiana",
    rezago: "El índice de precios al consumidor del Gran Buenos Aires (IPC-GBA) se publica a mediados del mes siguiente (alrededor de 1 mes).",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Índice de Precios al Consumidor del Gran Buenos Aires — alquiler de la vivienda",
      serie: "Planilla sh_ipc_aperturas.xls · hoja Índices aperturas · región Gran Buenos Aires · Alquiler de la vivienda y Nivel general",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-31",
      acceso: "Automático: planilla histórica original del INDEC, con validación de región, conceptos y continuidad mensual.",
    },
    transformaciones: [
      "La tarjeta muestra el alquiler real: el nivel del alquiler de la vivienda dividido por el nivel general de precios del mismo aglomerado, ambos contra su promedio del 4º trimestre de 2023 (= 100). Por encima de 100, el alquiler subió más que el resto de los precios desde fines de 2023; por debajo, menos.",
      "El componente que puntúa es la misma cuenta invertida: el promedio del 4º trimestre de 2023 sobre el nivel del mes, de modo que, como en los demás componentes, por encima de 100 signifique mejora. La tarjeta y la serie del gráfico muestran el mismo valor; el puntaje se calcula aparte, con la cuenta invertida.",
      "Se compara contra el índice general del Gran Buenos Aires y no contra el nacional: dividir un precio de una plaza por el índice de otra mezclaría dos mercados en el mismo cociente.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de presión de precios; hasta octubre de 2026 pesaba el doble.",
      "Entra por debajo de tarifas y alimentos porque el alquiler golpea a los hogares inquilinos —alrededor de un tercio de los urbanos— mientras los otros dos pesan sobre todos.",
      "Es el único componente del cinturón que mide el costo de la vivienda, un gasto fijo que ningún otro captura.",
    ],
    limitaciones: [
      "Sólo mide el Gran Buenos Aires. El INDEC también publica aperturas de alquiler para otras regiones; el monitor conserva GBA y no representa el mercado del interior.",
      "Mide el alquiler que releva el IPC, que sigue contratos vigentes; los valores de los contratos nuevos pueden moverse antes.",
      "No distingue entre hogares propietarios e inquilinos: el índice describe el precio, no cuántos lo pagan.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización.",
    revisiones: "Re-descarga completa por actualización; base fija en el 4º trimestre de 2023.",
    cambios: [
      { fecha: "2026-07-20", cambio: "Alta del indicador: la dimensión de precios no medía el costo de la vivienda." },
      { fecha: "2026-09-08", cambio: "La API discrepaba del original sin que lo explicara un rebase. Se reconstruyen tarjeta e historia desde la planilla INDEC, conservando GBA, base 4º trimestre de 2023 y pesos. La revisión del índice de impacto social no representa una variación económica nueva.", adr: "0291" },
      { fecha: "2026-10-27", cambio: "Cede la mitad de su peso (de 20% a 10% dentro de precios) al alquiler pedido en los avisos de UdeSA – Mercado Libre, que mide la misma vivienda desde el mercado de contratos nuevos. Alimentos y servicios públicos no cambian.", adr: "0386" },
      { fecha: "2026-10-29", cambio: "La tarjeta y su serie dejan de mostrar la variación mensual nominal y pasan a mostrar el alquiler real contra el 4º trimestre de 2023 (= 100), para que se lea cuánto se encareció desde entonces. Se rotula «Alquiler real (INDEC)». El puntaje no cambia.", adr: "0411" },
      { fecha: "2026-11-07", cambio: "Se rotula «Alquiler real, contratos vigentes (INDEC)» y la explicación arranca por la diferencia entre las dos tarjetas de alquiler —contratos vigentes contra avisos—, que antes quedaba escondida en el detalle (pedido de Luis Babino). El cálculo no cambia." },
    ],
  },
  alquiler_udesa_real: {
    tipo: "indicador",
    id: "alquiler_udesa_real",
    cinturon: "vida_cotidiana",
    rezago: "El informe del Área Metropolitana de Buenos Aires (AMBA) sale entre el último día del mes y los primeros del siguiente; el punto necesita además el índice de precios al consumidor (IPC) del mismo mes, que el Instituto Nacional de Estadística y Censos (INDEC) publica a mediados del mes siguiente (alrededor de 1,5 meses).",
    fuente: {
      organismo: "Universidad de San Andrés (Centro de Estudios Cuantitativos en Negocios) y Mercado Libre Inmuebles",
      operacion: "Indicadores UdeSA – Mercado Libre: relevamiento de precio de propiedad y alquileres, AMBA",
      serie: "Variaciones del precio de alquiler en pesos corrientes de los departamentos de AMBA (interanual e intermensual), apartado «Alquiler» del informe mensual (PDF); reconstruidas como nivel y deflactadas con el nivel general del IPC del Gran Buenos Aires (INDEC)",
      url: "https://www.udesa.edu.ar/indices-mercado-libre",
      acceso: "Manual: una vez por mes se lee el PDF de AMBA y se carga la cifra con su frase textual y el enlace al informe en data/vida/alquiler_udesa.json (guía en scripts/vida_cotidiana/cargar_alquiler_udesa.py). Si pasan 45 días sin carga, el pipeline avisa.",
    },
    transformaciones: [
      "La fuente no publica niveles, sólo variaciones. El nivel nominal es una reconstrucción de CIGOB, mes a mes en orden cronológico: septiembre de 2023 vale 100; desde octubre de 2023, si la variación interanual del mes está publicada y se conoce el nivel de doce meses antes, el nivel es ése multiplicado por (1 + la interanual); si no, y se conoce el nivel del mes anterior, se usa la variación intermensual publicada; si tampoco, el mes queda sin nivel. Los meses sin dato no se rellenan ni se interpolan.",
      "Se prefiere la interanual publicada porque encadenar las intermensuales da sistemáticamente menos que las interanuales que el propio informe publica; por eso la intermensual se usa sólo donde no hay interanual.",
      "La tarjeta muestra el alquiler real: el nivel nominal reconstruido dividido por el nivel general del IPC del Gran Buenos Aires, ambos contra su promedio de octubre a diciembre de 2023 (= 100). Por debajo de 100, el alquiler pedido es más barato en términos reales que a fines de 2023.",
      "El componente que puntúa es la misma construcción que la del alquiler del IPC: 100 por el promedio del 4º trimestre de 2023 sobre el nivel del mes, de modo que por encima de 100 signifique alivio. Como los demás componentes, se topea en 140.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de presión de precios.",
      "El peso sale de la mitad del que tenía el alquiler del IPC (20% → 10%): son dos miradas al mismo gasto, la de los contratos vigentes y la de los avisos nuevos. Alimentos (35%) y servicios públicos (45%) quedan como estaban.",
    ],
    dobleUso: "Mide el mismo gasto que el alquiler del IPC (contratos vigentes) desde el mercado de contratos nuevos; por eso comparten el peso que la dimensión le asigna a la vivienda.",
    limitaciones: [
      "Son precios de avisos publicados, no de contratos firmados: el alquiler que se pide no es el que se pacta ni el que paga quien ya alquila.",
      "Sólo cubre departamentos del Área Metropolitana de Buenos Aires (la Ciudad de Buenos Aires y el Gran Buenos Aires) y no representa el interior del país.",
      "Es carga manual: depende de que alguien lea el PDF cada mes. Si no se carga, la tarjeta conserva el último valor como desactualizado.",
      "La fuente no publica condiciones de reutilización ni el conjunto de datos (el informe dice que está en la página, pero sólo hay PDF). Las cifras se citan con su frase y su enlace.",
      "El informe expresa la variación interanual de AMBA recién desde junio de 2025; antes sólo da la intermensual. Hasta entonces el nivel sale de encadenar variaciones mensuales, que acumulan error y dan menos que las interanuales publicadas, así que el tramo previo a esa fecha es el menos firme.",
      "El informe de abril de 2024 no separa departamentos de casas: da una sola cifra para ambos y es la que se usa. Los meses en que el informe no trae la variación necesaria (noviembre de 2024 y los primeros meses de 2025) no tienen nivel; la serie tiene huecos y la cadena se reanuda donde hay interanual publicada.",
      "La mediana de avisos puede cambiar por composición: más avisos de un barrio o tipo de departamento mueven la cifra sin que cambie el precio de un departamento dado.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; si no hay dato utilizable, la dimensión renormaliza entre los otros tres componentes de precios.",
    revisiones: "Cada mes se carga una vez; si UdeSA corrige un informe se reemplaza la entrada con su frase y su fecha de carga. El IPC se recalcula en cada corrida.",
    cambios: [
      { fecha: "2026-10-27", cambio: "Alta del indicador por pedido de la reunión del 26 de octubre: suma el costo del alquiler que se pide hoy, no sólo el de los contratos vigentes.", adr: "0386" },
      { fecha: "2026-10-29", cambio: "Pasa de la variación real interanual a un nivel real contra el 4º trimestre de 2023 (= 100), como los demás componentes de precios. La fuente no publica niveles: se reconstruyen con la interanual publicada y, donde falta, con la intermensual; los meses sin dato no se rellenan. Se carga la cifra de abril de 2024, que el informe da junta para departamentos y casas. Se rotula «Alquiler real (Universidad de San Andrés – Mercado Libre)». El peso no cambia.", adr: "0411" },
      { fecha: "2026-11-07", cambio: "Se rotula «Alquiler real, avisos (Universidad de San Andrés – Mercado Libre)» y la explicación arranca por la diferencia entre las dos tarjetas de alquiler —contratos vigentes contra avisos—, que antes quedaba escondida en el detalle (pedido de Luis Babino). El cálculo no cambia." },
    ],
  },
  peso_tarifas: {
    tipo: "indicador",
    id: "peso_tarifas",
    cinturon: "vida_cotidiana",
    rezago: "El Instituto Interdisciplinario de Economía Política (IIEP) publica durante el mismo mes una estimación de la canasta y de la remuneración imponible promedio de los trabajadores estables (RIPTE) del período.",
    fuente: {
      organismo: "Instituto Interdisciplinario de Economía Política (IIEP) de la Universidad de Buenos Aires y el Consejo Nacional de Investigaciones Científicas y Técnicas, Observatorio de Tarifas y Subsidios",
      operacion: "Canasta de Servicios Públicos del Área Metropolitana de Buenos Aires (AMBA) sobre salario RIPTE",
      serie: "Electricidad, gas, agua y transporte de un hogar representativo · porcentaje del RIPTE",
      url: "https://economicas.uba.ar/iiep/category/tarifassubsidios/",
      acceso: "Automático: páginas mensuales del reporte de Tarifas y Subsidios.",
    },
    transformaciones: [
      "El IIEP suma las facturas mensuales de electricidad, gas, agua y transporte para un hogar representativo del AMBA.",
      "La tarjeta publica esa canasta como porcentaje del salario RIPTE estimado por el propio reporte.",
      "El total se separa usando la participación del transporte que publica el IIEP. Agua+energía se compara con 10% del ingreso y transporte con 5%; cada exceso de 2,5 puntos agrega 5 de tensión. Se toma el peor grupo y el índice que entra al índice de impacto social es 125 − 5 × tensión.",
    ],
    incidenciaTexto: [
      "Integra la dimensión de presión de precios.",
      "Las anclas son externas y comparables por variable: el Banco Mundial ubica agua+energía en un rango indicativo de 10–15% del ingreso y el Programa de las Naciones Unidas para los Asentamientos Humanos (ONU-Hábitat) recomienda que el transporte público no supere 5%. Se aplican por separado: un exceso en transporte no se compensa con energía barata, ni al revés.",
      "Reemplaza como dato visible al índice de precios al consumidor de regulados sobre la remuneración imponible promedio de los trabajadores estables (RIPTE), que no medía una canasta de tarifas ni una participación del ingreso.",
    ],
    limitaciones: [
      "Representa un hogar tipo del AMBA y no al país entero; consumo, segmentación y cuadros tarifarios varían por hogar y jurisdicción.",
      "El denominador es RIPTE: representa empleo formal estable, no el ingreso mediano de todos los hogares.",
      "Las referencias internacionales usan ingreso o presupuesto del hogar; el RIPTE es un salario formal individual. La comparación es una escala de asequibilidad del ingreso formal representativo, no una estimación de pobreza energética de todos los hogares.",
      "La serie exacta reconstruida comienza en diciembre de 2025, cuando los informes PDF pasan a expresar en texto tanto la carga sobre el salario como la participación del transporte. Los meses anteriores no se estiman leyendo puntos de un gráfico.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; si no hay dato utilizable, la dimensión renormaliza entre alimentos, alquiler (IPC) y alquiler pedido (UdeSA).",
    revisiones: "Re-descarga completa de las páginas mensuales; las anclas de 10% para agua+energía y 5% para transporte son fijas y no se recalibran con el resultado argentino.",
    cambios: [
      { fecha: "2026-08-21", cambio: "IPC Regulados/RIPTE se reemplaza por la canasta efectiva IIEP/RIPTE. Conserva su peso; agua+energía y transporte pasan a anclas internacionales propias, sin usar como vara el 4º trimestre de 2023 subsidiado." },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social base-100 como nivel de regulados contra el salario (decisión superada el 21 de agosto de 2026).", adr: "0232" },
    ],
  },

  consumo_carne_vacuna: {
    tipo: "indicador",
    id: "consumo_carne_vacuna",
    cinturon: "vida_cotidiana",
    rezago: "Las series mensuales de la Secretaría de Agricultura salen con unas semanas de demora (septiembre se publicó en octubre). El titular y el índice avanzan juntos: son el mismo dato.",
    fuente: {
      organismo: "Secretaría de Agricultura, Ganadería y Pesca (SAGYP)",
      operacion: "Consumo aparente de carne vacuna por habitante, promedio móvil de 12 meses, de la tabla «Comercialización carne bovina» de los «Principales indicadores del sector bovino» (mensual). Consumo aparente = producción − exportaciones + importaciones; per cápita con la población 2022-2040 del Instituto Nacional de Estadística y Censos (INDEC).",
      url: "https://www.magyp.gob.ar/sitio/areas/bovinos/informacion_sectorial",
      acceso: "Automático: lectura mensual de los tres archivos; lo leído se acumula, así que un mes que la fuente deja de publicar se conserva.",
    },
    transformaciones: [
      "El titular es el consumo por habitante del último mes publicado, en kilos por año.",
      "Componente del índice: ese mismo consumo rebaseado a 100 = promedio del 4º trimestre de 2023 (menos consumo por habitante = deterioro).",
      "La edición vigente de la fuente trae desde enero de 2024. Diciembre de 2023 es el anual oficial de 2023; octubre y noviembre se despejan del propio promedio móvil con los meses de 2024 y los de fines de 2022 de una edición anterior. Con cualquier supuesto razonable sobre esa edición, la base se mueve ±0,04 kg.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo. Puntúa como indicador aspiracional junto al total de las tres carnes, mitad y mitad del mismo peso: la vacuna cuenta dentro del total y además sola, a propósito.",
      "Mide específicamente la vacuna porque es el corte aspiracional del consumo argentino y la carne que más cayó en el mandato.",
      "Se publica junto al total de las tres carnes, para que el lector vea si la caída de la vacuna se compensa con aviar y porcina (sustitución) o no (menos carne en total).",
      "La Cámara de la Industria y Comercio de Carnes y Derivados de la República Argentina (CICCRA) publica un número parecido pero distinto para el mismo mes: son dos relevamientos con metodología propia. Se usa SAGYP porque es la fuente que tiene la serie de las tres carnes con el mismo método; CICCRA queda de respaldo del titular si SAGYP no trae el mes.",
    ],
    limitaciones: [
      "El nivel es consumo «aparente», no medición de hogares: no observa lo que come una familia, sino lo que queda en el mercado interno.",
      "No descuenta variaciones de stock: un mes con mucha carne en cámaras se lee como consumo. El promedio de 12 meses lo atenúa.",
      "El equipo cita un «promedio histórico alrededor de 73 kg por habitante por año» de referencia: no se publica acá porque no hay fuente citable y verificable para ese número dentro de este repo (ni en la serie propia, que arranca en 2023, ni en un documento oficial localizable). Se prefiere no publicar el dato a publicarlo sin respaldo.",
      "El pasaje a per cápita usa una proyección de población, no un censo del mes.",
    ],
    faltantes: "Si la fuente no publica o cambia de formato, el titular y el índice quedan en el último mes leído y se marcan desactualizados; el titular tiene respaldo en CICCRA.",
    revisiones: "Los datos son provisorios. Cada lectura pisa los meses que la fuente revisó; los que ya no publica se conservan como estaban.",
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Consumo». Su peso interno pasa de 1,53% a 5,44%; su peso en el índice no cambia (0,43%).", adr: "0373" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social el consumo de carne VACUNA (CICCRA), con línea de base documentada." },
      { fecha: "2026-08-12", cambio: "Se suma el consumo total de las tres carnes y la matriz que distingue sustitución de pérdida de acceso; el nivel pasa al tablero de SAGYP." },
      { fecha: "2026-08-20", cambio: "Pasa a puntuar el TOTAL y no la vacuna, con la serie reconstruida desde la faena del INDEC hasta el 4º trimestre de 2023. La vacuna queda como diagnóstico dentro de la matriz. El componente pasa de 89,3 a 95,0 sin mover el índice del cinturón.", adr: "0217" },
      { fecha: "2026-09-15", cambio: "Vuelve a puntuar por separado, a pedido explícito de sumar la carne vacuna como indicador propio. El componente `consumo_carnes_total` deja de puntuar y se reemplaza por ésta y por `consumo_carnes_otras`, con el peso nominal repartido en la misma proporción con la que cada una pesaba en el total al 4º trimestre de 2023 (52,3% / 47,7%), sin tocar el peso de ningún otro componente.", adr: "0322" },
      { fecha: "2026-09-16", cambio: "Se retira el «promedio histórico alrededor de 73 kg» sin fuente citable, se declara la divergencia entre la Secretaría de Agricultura, Ganadería y Pesca (SAGYP) y la Cámara de la Industria y Comercio de Carnes y Derivados de la República Argentina (CICCRA) (46,75 contra 46,0 kg) y se corrige el 52,0%/48,0% de la entrada anterior por el 52,3%/47,7% que efectivamente usa el reparto de pesos.", adr: "0325" },
      { fecha: "2026-09-24", cambio: "Sigue puntuando, ahora como indicador aspiracional junto al total de las tres carnes (mitad y mitad del mismo peso), que vuelve a puntuar a pedido del equipo. Aviar + porcina deja de puntuar.", adr: "0339" },
      { fecha: "2026-10-28", cambio: "Puntúa el consumo, no la faena. El titular y el puntaje salen del mismo dato: el consumo aparente por habitante de la Secretaría de Agricultura, mes a mes. Hasta acá el titular mostraba el consumo y el puntaje seguía la faena del INDEC, que es producción y no descuenta exportaciones. Con el dato de agosto el componente pasa de 88,5 a 86,4: la faena caía menos que el consumo porque se exporta más.", adr: "0392" },
      { fecha: "2026-12-18", cambio: "Vuelve a su peso de antes del 12 de diciembre: la nafta y la luz por habitante, que habían entrado a «Consumo» con 10% cada una, salen del índice hasta acordar con qué peso entran. Entre el 12 y el 18 de diciembre de 2026 el seguimiento diario las incluyó.", adr: "0450" },
    ],
  },
  consumo_carnes_total: {
    tipo: "indicador",
    id: "consumo_carnes_total",
    cinturon: "vida_cotidiana",
    rezago: "Las series mensuales de la Secretaría de Agricultura salen con unas semanas de demora (septiembre se publicó en octubre). El titular y el índice avanzan juntos: son el mismo dato.",
    fuente: {
      organismo: "Secretaría de Agricultura, Ganadería y Pesca (SAGYP)",
      operacion: "Suma del consumo aparente por habitante, promedio móvil de 12 meses, de las tres carnes: vacuna («Principales indicadores del sector bovino»), aviar («Indicadores de oferta y demanda» del área avícola) y porcina («Evolución mensual de los indicadores» del área porcina). Las tres usan la población 2022-2040 del Instituto Nacional de Estadística y Censos (INDEC) y su suma reproduce el total del tablero de consumo de carnes.",
      url: "https://www.magyp.gob.ar/sitio/areas/bovinos/informacion_sectorial",
      acceso: "Automático: lectura mensual de los tres archivos; lo leído se acumula, así que un mes que la fuente deja de publicar se conserva.",
    },
    transformaciones: [
      "El titular es la suma del consumo por habitante de las tres carnes en el último mes que las tres publicaron, en kilos por año.",
      "Componente del índice: esa misma suma rebaseada a 100 = promedio del 4º trimestre de 2023 (menos consumo por habitante = deterioro).",
      "El 4º trimestre de 2023 de la vacuna se reconstruye como se explica en su ficha; aviar y porcina lo publican directamente.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo, mitad y mitad con la carne vacuna, que se sigue aparte como indicador aspiracional.",
      "Reúne tres carnes para evitar interpretar la vacuna de forma aislada. El total y su composición son agregados: no identifican sustitución dentro de los mismos hogares ni distribución del acceso. Los kilos de carne tampoco equivalen a una medición de proteína ingerida.",
      "La composición se publica junto al color: qué parte del consumo sigue siendo vacuna, y si el total se sostiene o cae con ella.",
    ],
    limitaciones: [
      "El nivel es consumo «aparente», no medición de hogares: no observa lo que come una familia, sino lo que queda en el mercado interno.",
      "No descuenta variaciones de stock: un mes con mucha carne en cámaras se lee como consumo. El promedio de 12 meses lo atenúa.",
      "Sólo cubre las tres carnes. Huevo, lácteos, pescado y legumbres también son proteína y también muestran sustitución; sus fuentes no tienen la frecuencia necesaria para un seguimiento mensual.",
      "El pasaje a per cápita usa una proyección de población, no un censo del mes.",
    ],
    faltantes: "Si una de las tres fuentes no publica, el total queda en el último mes con las tres y se marca desactualizado.",
    revisiones: "Los datos son provisorios. Cada lectura pisa los meses que la fuente revisó; los que ya no publica se conservan como estaban.",
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Consumo». Su peso interno pasa de 1,53% a 5,44%; su peso en el índice no cambia (0,43%). Sobre si mide consumo o producción: el nivel es el consumo aparente por habitante de la Secretaría de Agricultura —producción menos exportaciones más importaciones—, pero el movimiento mes a mes sale de la faena del INDEC, que es producción; un cambio en las exportaciones se lee como cambio de consumo hasta que la Secretaría actualiza su tablero.", adr: "0373" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social el consumo de carne VACUNA (CICCRA), con línea de base documentada." },
      { fecha: "2026-08-12", cambio: "Se suma el consumo total de las tres carnes y la matriz que distingue sustitución de pérdida de acceso; el nivel pasa al tablero de SAGYP." },
      { fecha: "2026-08-20", cambio: "Pasa a puntuar el TOTAL y no la vacuna, con la serie reconstruida desde la faena del INDEC hasta el 4º trimestre de 2023. La vacuna queda como diagnóstico dentro de la matriz. El componente pasa de 89,3 a 95,0 sin mover el índice del cinturón.", adr: "0217" },
      { fecha: "2026-08-25", cambio: "Cambia qué pasa con la tarjeta cuando la fuente no contesta, no cómo se mide. Su publicación vivía dentro de la rama que comprueba si SAGYP trajo el mes, así que un corte de la fuente no la degradaba: la hacía desaparecer del tablero. A diferencia del consumo de carne vacuna, este componente no tiene respaldo en CICCRA, y la rama de respaldo publicaba la vacuna y se olvidaba del total. Pasó de verdad ese mismo día: el colector devolvió vacío y el informe salió con un indicador menos, sin que ninguna verificación lo notara. Desde ahora se publica siempre, con el valor en blanco si la fuente falló, y el mecanismo que arrastra el último dato bueno lo marca como desactualizado. El valor, la serie y el método no cambian.", adr: "0267" },
      { fecha: "2026-09-15", cambio: "Deja de puntuar: se reemplaza por la carne vacuna y aviar + porcina por separado.", adr: "0322" },
      { fecha: "2026-09-24", cambio: "Vuelve a puntuar el total de las tres carnes, a pedido del equipo, junto con la carne vacuna como indicador aspiracional (mitad y mitad del mismo peso). Aviar + porcina deja de puntuar y su nivel se lee dentro de esta tarjeta.", adr: "0339" },
      { fecha: "2026-10-28", cambio: "Puntúa el consumo, no la faena. El titular y el puntaje salen del mismo dato: la suma del consumo aparente por habitante de las tres carnes de la Secretaría de Agricultura, mes a mes. Hasta acá el titular mostraba el consumo y el puntaje seguía la faena del INDEC, que es producción y no descuenta exportaciones.", adr: "0392" },
      { fecha: "2026-12-18", cambio: "Vuelve a su peso de antes del 12 de diciembre: la nafta y la luz por habitante, que habían entrado a «Consumo» con 10% cada una, salen del índice hasta acordar con qué peso entran. Entre el 12 y el 18 de diciembre de 2026 el seguimiento diario las incluyó.", adr: "0450" },
    ],
  },
  consumo_carnes_otras: {
    tipo: "indicador",
    id: "consumo_carnes_otras",
    cinturon: "vida_cotidiana",
    rezago: "Las series mensuales de la Secretaría de Agricultura salen con unas semanas de demora (septiembre se publicó en octubre). El titular y el índice avanzan juntos: son el mismo dato.",
    fuente: {
      organismo: "Secretaría de Agricultura, Ganadería y Pesca (SAGYP)",
      operacion: "Suma del consumo aparente por habitante, promedio móvil de 12 meses, de aviar («Indicadores de oferta y demanda» del área avícola) y porcina («Evolución mensual de los indicadores» del área porcina).",
      url: "https://www.magyp.gob.ar/sitio/areas/bovinos/informacion_sectorial",
      acceso: "Automático: lectura mensual de los tres archivos; lo leído se acumula, así que un mes que la fuente deja de publicar se conserva.",
    },
    transformaciones: [
      "Suma del consumo por habitante de aviar y porcina, promedio móvil de 12 meses.",
      "Componente del índice: el resultado rebaseado a 100 = promedio del 4º trimestre de 2023.",
    ],
    incidenciaTexto: [
      "Entra al índice de impacto social junto con `consumo_carne_vacuna`, en reemplazo del compuesto único `consumo_carnes_total`: separadas, evitan que la caída de la vacuna quede diluida por el sostén de pollo y cerdo, y viceversa.",
      "Al 4º trimestre de 2023, aviar+porcina pesaban 47,7% de la faena total de las tres carnes (vacuna 52,3%); el peso nominal del antiguo componente se repartió en esa proporción.",
      "Se publica junto a la vacuna y al total, para que el lector vea si la sustitución compensa la caída de la vacuna (esta serie sube o se sostiene mientras la vacuna cae) o no (las dos caen juntas).",
    ],
    limitaciones: [
      "El nivel es consumo «aparente», no medición de hogares.",
      "No descuenta variaciones de stock: un mes con mucha carne en cámaras se lee como consumo.",
      "Sólo cubre aviar y porcina. Huevo, lácteos, pescado y legumbres también son proteína; sus fuentes no tienen la frecuencia necesaria para un seguimiento mensual.",
      "El pasaje a per cápita usa una proyección de población, no un censo del mes.",
    ],
    faltantes: "Si una de las dos fuentes no publica, la serie queda en el último mes con las dos.",
    revisiones: "Cada lectura pisa los meses que la fuente revisó.",
    cambios: [
      { fecha: "2026-09-15", cambio: "Nace del reemplazo de `consumo_carnes_total`: antes el aviar y la porcina sólo entraban sumados a la vacuna en un único compuesto; ahora tienen componente propio con el peso proporcional que tenían dentro de ese total.", adr: "0322" },
      { fecha: "2026-09-16", cambio: "Se corrige el 48,0%/52,0% de la entrada anterior por el 47,7%/52,3% real, y el texto que explica el color deja de repetir el párrafo de `consumo_carne_vacuna` — ahora nombra su propio nivel (aviar+porcina) y sus componentes.", adr: "0325" },
      { fecha: "2026-09-24", cambio: "Deja de puntuar. Lo reemplaza el total de las tres carnes, que vuelve a puntuar junto con la carne vacuna; el nivel de aviar + porcina se lee dentro de la tarjeta del total.", adr: "0339" },
      { fecha: "2026-10-28", cambio: "La serie pasa de la faena del Instituto Nacional de Estadística y Censos (INDEC) al consumo aparente por habitante de la Secretaría de Agricultura, igual que la vacuna y el total. No puntúa.", adr: "0392" },
    ],
  },
  pobreza_nowcast: {
    tipo: "indicador",
    id: "pobreza_nowcast",
    cinturon: "vida_cotidiana",
    rezago: "El informe mensual sale a mediados del mes siguiente al que describe. La referencia oficial del Instituto Nacional de Estadística y Censos (INDEC) llega dos veces al año y con más demora.",
    fuente: {
      organismo: "Universidad Torcuato Di Tella (estimación mensual) e INDEC (referencia oficial)",
      operacion: "Nowcast de pobreza: porcentaje de personas en hogares con ingresos por debajo de la línea, estimado mes a mes; y Encuesta Permanente de Hogares del INDEC para el contraste",
      serie: "Informes mensuales del nowcast desde enero de 2025 + serie semestral oficial del INDEC desde 2003",
      url: "https://www.utdt.edu/profesores/mrozada/pobreza",
      acceso: "Automático: los informes mensuales se descubren desde el listado de la universidad y cada uno se procesa una sola vez; la serie oficial sale de la interfaz pública de series de tiempo.",
    },
    transformaciones: [
      "Puntúa contra cortes fijos, como la inflación, y no contra el segundo semestre de 2023, cuya pobreza (41,7%) era de crisis: hasta 20% es verde, el nivel de la región (Uruguay, Paraguay y Chile rondan 16% a 17%); hasta 30% amarillo, lo mejor de la Argentina reciente (25,7% en 2017, 28,2% a fines de 2025); hasta 40% naranja, lo que rondó entre 2019 y 2023; y por encima, rojo. Entre cortes el componente se interpola en línea recta.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de ingresos.",
      "Cubre lo que el indicador de salario no puede ver: la brecha entre salario y canasta compara salario REGISTRADO, así que sólo alcanza al empleo formal, mientras la pobreza cuenta personas, incluidos los hogares informales y los que no viven de un sueldo.",
    ],
    limitaciones: [
      "La estimación mensual y la medición oficial no coinciden en nivel: en los tres semestres en que se superponen, la mensual (semestre móvil que cierra en junio o diciembre) coincide con la oficial en el primero, queda 2,4 puntos por encima en el segundo y 0,7 por debajo en el tercero, sin un signo constante que se pueda corregir. Puntúa la mensual; la oficial se muestra al lado como referencia.",
      "El verde de 20% es una aspiración regional, no un piso histórico argentino: la serie confiable del INDEC nunca bajó de 25,7%.",
      "Es una estimación, no una medición: proyecta la pobreza a partir de ingresos y precios entre encuesta y encuesta. La referencia autorizada sigue siendo la del INDEC.",
      "No distingue intensidad: dos hogares apenas por debajo de la línea y dos muy por debajo cuentan igual.",
    ],
    faltantes: "Si un mes no publica informe, el componente mantiene el último valor disponible y el cinturón renormaliza los pesos de su dimensión.",
    revisiones: "La universidad puede revisar meses previos al recalcular su modelo, y el INDEC actualiza la línea de pobreza; se re-descarga la serie completa en cada corrida. Cada informe declara dos veces a qué semestre corresponde —en el título y en el texto— y las dos leyendas se escriben a mano, así que a veces una de ellas quedó del mes anterior; se toma la más reciente de las dos y se verifica que la serie no quede con meses faltantes, porque la publicación es mensual y un mes ausente indicaría una leyenda mal puesta antes que un informe no publicado.",
    cambios: [
      { fecha: "2026-11-04", cambio: "Deja de compararse contra el segundo semestre de 2023 (41,7%, una base de crisis que pintaba de verde cualquier mejora) y pasa a cortes fijos: hasta 20% verde, hasta 30% amarillo, hasta 40% naranja y por encima rojo. Con el 31,3% de agosto de 2026 pasa de verde a naranja: el componente baja de 133,2 a 93,7. Ya no hace falta empalmar la base del INDEC con la estimación mensual.", adr: "0425" },
      { fecha: "2026-11-04", cambio: "El gráfico arranca en el segundo semestre de 2023, la base contra la que se lee el indicador, como el resto de los gráficos; antes la serie oficial del INDEC se mostraba desde 2003. Se revisó el empalme con la estimación mensual de la Di Tella: en los tres semestres que se solapan la diferencia es de 0,0, +2,4 y −0,7 puntos, sin un signo constante que permita corregirla, así que las dos series se muestran sin ajuste. No cambia el valor ni el puntaje.", adr: "0424" },
      { fecha: "2026-10-28", cambio: "La serie oficial del INDEC se fechaba seis meses tarde y la base tomaba el primer semestre de 2023 (40,1%) en vez del segundo (41,7%). Se fecha cada semestre en su inicio; el componente sube de unos 128,1 a unos 133,2 y el contraste con la estimación mensual se recalcula (0,0 · +2,4 · −0,7 puntos).", adr: "0394" },
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Ingresos» junto al salario. Su peso interno pasa de 25,37% a 35,31%; su peso en el índice no cambia (7,12%).", adr: "0373" },
      { fecha: "2026-07-16", cambio: "Alta como estimación mensual publicada junto a la medición oficial, sin integrar el índice." },
      { fecha: "2026-07-30", cambio: "Entra al índice con 25% de la dimensión de ingresos y consumo. Hasta entonces era una tarjeta visible que no puntuaba, una categoría que el equipo dio de baja: un indicador integra las dimensiones de su índice o no se publica. Se decidió que corresponde a este cinturón y no al macroeconómico, porque las dimensiones de aquel son condiciones de la economía y la pobreza es el resultado social que este cinturón ya mide. Los cuatro componentes previos de la dimensión cedieron peso proporcionalmente y conservan su orden relativo." },
    ],
  },

  ocupacion_eph: {
    tipo: "indicador",
    id: "ocupacion_eph",
    cinturon: "vida_cotidiana",
    rezago: "Trimestral. El Instituto Nacional de Estadística y Censos (INDEC) publica el trimestre unos 80 días después de su cierre (el 2º trimestre de 2026 estaba en la interfaz de programación pública antes del 20 de septiembre de 2026); la fecha del dato es el inicio del trimestre, así que el tope de 280 días de la card cubre un ciclo completo de publicación.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC) — Encuesta Permanente de Hogares (EPH) continua",
      operacion: "EPH — tasa de empleo, total de 31 aglomerados urbanos, trimestral",
      serie: "42.3_EPH_PUNTUATAL_0_M_24 · API de datos.gob.ar",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-31-58",
      acceso: "Automático: API pública de series de tiempo.",
    },
    transformaciones: [
      "La tasa de empleo es la población ocupada sobre la población total. El indicador es su diferencia en puntos porcentuales contra el MISMO trimestre de 2023, antes del mandato: se compara la misma estación porque la EPH no viene desestacionalizada.",
      "Componente del índice: 100 + 10 × la diferencia en puntos. Cada décima de punto vale 1 punto del índice: la tasa se mueve poco (en veinte años, salvo la pandemia, cambió menos de un punto por año casi siempre) y un punto de tasa son cientos de miles de puestos. Igual que en 2023 da 100; no se invierte, más ocupación es mejor.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de empleo: es su componente principal.",
    ],
    limitaciones: [
      "Mide cuánta gente de la población total tiene empleo, no su calidad: no distingue formal de informal ni jornada completa de parcial. Para eso está informalidad.",
      "Cubre los 31 aglomerados urbanos de la EPH, no las zonas rurales ni los pueblos chicos.",
      "La encuesta tiene error muestral de unas décimas de punto: con esta escala, un trimestre puede moverse unos puntos del índice sin que el empleo haya cambiado de verdad. Conviene leer la serie, no un trimestre suelto.",
    ],
    faltantes: "Si falla la fuente, se conserva el último valor disponible con su fecha y marcado como desactualizado. Si no hay dato utilizable, el peso pasa a informalidad, el otro componente de empleo.",
    revisiones: "La encuesta se revisa; la re-descarga completa por actualización adopta las revisiones.",
    cambios: [
      { fecha: "2026-10-29", cambio: "La card vuelve a mostrar sólo la tasa de empleo: se saca de su explicación el conteo de empleadores inscriptos en ARCA. Un dato que no puntúa no va dentro de la tarjeta de otro indicador. El padrón se sigue descargando y guardando cada mes como archivo, sin publicarse en el sitio.", adr: "0412" },
      { fecha: "2026-10-27", cambio: "Se compara contra el mismo trimestre de 2023 y no contra el año anterior, y cada décima de punto vale 1 punto del índice (antes, un punto de tasa valía 2,2): con la escala anterior el componente quedaba siempre cerca de 100. Con el 2º trimestre de 2026 (45,0% contra 44,6%) da 104.", adr: "0383" },
      { fecha: "2026-10-27", cambio: "Entra al índice de impacto social como componente principal de la dimensión de empleo (60%), por decisión de la reunión del 26 de octubre de 2026: la dimensión pasa a medir cuánta gente trabaja. El padrón de ARCA de empleadores, previsto como complemento, no tiene serie pública reproducible y queda afuera.", adr: "0383" },
      { fecha: "2026-10-27", cambio: "Se guarda todos los meses la cantidad de empleadores inscriptos en ARCA, incluidos los que no tienen personal declarado, y se muestra dentro de la explicación de esta card. No puntúa: lo hará con 12 meses de registro, con un ADR propio. El registro mensual arranca en octubre de 2026 porque ARCA no conserva archivos anteriores; se agregan tres puntos de copias del Internet Archive (junio de 2020, abril de 2021, agosto de 2024).", adr: "0389" },
    ],
  },

  informalidad: {
    tipo: "indicador",
    id: "informalidad",
    cinturon: "vida_cotidiana",
    rezago: "El informe trimestral sale unos 80 días después del cierre del trimestre; la planilla anual de informalidad, una vez al año, con el cuarto trimestre.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC) — Encuesta Permanente de Hogares (EPH)",
      operacion: "EPH — asalariados informales sin aportes propios, trimestral",
      serie: "Planilla de informalidad laboral (cuadro 4.1) y planilla del informe de mercado de trabajo (cuadro 1.5) · INDEC",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-31-58",
      acceso: "Automático: se descargan las planillas Excel que el INDEC publica junto con los informes.",
    },
    transformaciones: [
      "Qué cuenta como informal: el asalariado sin descuento jubilatorio que tampoco se paga sus aportes por su cuenta. El que factura con monotributo o como autónomo, aunque no tenga descuento, no cuenta. El INDEC publica esta separación desde el cuarto trimestre de 2023, por el cambio de cuestionario.",
      "Hasta el último trimestre que cubre la planilla anual de informalidad se usa su cifra oficial. Para los trimestres posteriores se calcula: porcentaje de asalariados sin descuento jubilatorio por la proporción que no tiene aportes propios, ambos del informe de mercado de trabajo; cuando sale la planilla anual, la cifra oficial reemplaza al cálculo.",
      "Componente del índice: la tasa rebaseada de forma invertida (menos informalidad = mejora) contra el trimestre del arranque del mandato (4º trimestre de 2023).",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de empleo: es el complemento de la ocupación EPH, que es el principal. Su suerte está en análisis.",
    ],
    limitaciones: [
      "Solo asalariados: no captura la informalidad cuentapropista.",
      "Descontar al que se paga sus aportes es discutible: quien factura con monotributo cotiza, pero no tiene vacaciones pagas ni indemnización por despido. Se sigue la cifra oficial del INDEC, y la definición anterior, que los contaba como informales, queda explicada en el registro de cambios.",
      "El cálculo de los trimestres que la planilla anual todavía no cubre difiere unas décimas de la cifra oficial, porque cambia el denominador; se corrige solo cuando el INDEC publica la planilla.",
      "Serie trimestral contra una base de un solo trimestre: sesgo estacional chico, aceptado y declarado.",
      "La serie trimestral pública original se discontinuó en 2020; la vigente la reemplaza desde el rediseño del componente.",
    ],
    faltantes: "Si falla la fuente, se conserva el último valor disponible con su fecha y marcado como desactualizado. Si no hay dato utilizable, el peso se redistribuye proporcionalmente entre los componentes disponibles de empleo. La brecha salarial pertenece a otra dimensión y no absorbe ese peso.",
    revisiones: "La encuesta se revisa; la re-descarga completa por actualización adopta las revisiones.",
    cambios: [
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social vía la serie anual disponible, invertida, con base en el año 2023." },
      { fecha: "2026-07-04", cambio: "Pasa a la serie trimestral con base exacta en el 4º trimestre de 2023 (la anual solo se actualizaba una vez al año y planchaba el componente)." },
      { fecha: "2026-10-27", cambio: "La dimensión de prospectivas de empleo pasa a llamarse Empleo y se replantea: el principal es ahora la ocupación de la EPH (60% de lo que puntúa) e informalidad queda como complemento con el 40%, que sube de 34,19% a 40% interno y de 8,27% a 9,68% del índice mientras el equipo decide qué hacer con ella. El peso nominal de la dimensión no cambia.", adr: "0383" },
      { fecha: "2026-10-29", cambio: "Pasa a medir los asalariados informales SIN aportes propios, la cifra oficial del INDEC: el asalariado sin descuento jubilatorio que se paga sus aportes (monotributo, autónomo) deja de contar como informal. Antes contaba a todo el que no tenía descuento, y castigaba como informal a un trabajador registrado que factura. La base sigue siendo el cuarto trimestre de 2023, ahora con la nueva definición.", adr: "0413" },
    ],
  },

  mortalidad_pymes: {
    tipo: "indicador",
    id: "mortalidad_pymes",
    cinturon: "vida_cotidiana",
    rezago: "Unos 3 meses. La Superintendencia de Riesgos del Trabajo (SRT) publica su serie histórica todos los meses, con el rezago del cierre administrativo de las declaraciones.",
    fuente: {
      organismo: "SRT — Superintendencia de Riesgos del Trabajo",
      operacion: "Serie histórica de partes empleadoras según tamaño de la nómina, cuadro 4.2: cantidad de empleadores con al menos una persona declarada con cobertura de ART, abierta por tramo de nómina, desde julio de 1996.",
      url: "https://www.srt.gob.ar/estadisticas/",
      acceso: "Automático: lectura mensual del XLSX publicado por la SRT.",
    },
    transformaciones: [
      "Recorte de pequeñas y medianas empresas (PyME): se SUMAN los tramos de 1 · 2 · 3 a 5 · 6 a 10 · 11 a 25 · 26 a 40 · 41 a 50 trabajadores. No se toma el total del sistema aunque el tramo PyME sea la enorme mayoría de los empleadores: el total incluye a las grandes, y el indicador dejaría de decir PyME apenas cambie esa proporción.",
      "Componente del índice: el NIVEL de empleadores activos rebaseado a 100 = promedio del 4º trimestre de 2023. No la variación neta del mes: el nivel acumulado dice cuántas empresas quedan respecto del arranque, que es la pregunta del informe, y no depende de la estacionalidad de un mes suelto.",
      "Una sola serie, en unidades, para el titular y para el índice — el rebase lo hace el motor. Antes se publicaban dos series distintas para el mismo indicador y nunca podían reconciliarse.",
    ],
    incidenciaTexto: [
      "NO PESA: desde octubre de 2026 no aporta al índice de impacto social. Hasta entonces pertenecía a la dimensión de prospectivas de empleo.",
      "Mide el cierre neto de empresas de forma directa: 491.484 empleadores PyME en el 4º trimestre de 2023 contra 460.777 en mayo de 2026, o sea 30.707 menos, un 6,2% de caída.",
      "Contraste que la misma fuente permite: las empresas de más de 500 trabajadores cayeron 3,8% en el mismo período. El fenómeno es del tramo chico, no de toda la economía.",
    ],
    limitaciones: [
      "Sólo ve empleadores con al menos una persona declarada: una empresa que despide a toda su nómina y sigue existiendo cuenta como baja, y una que nunca tuvo empleados no cuenta nunca.",
      "Es cobertura de riesgos del trabajo, no padrón tributario: el universo es el de las relaciones laborales registradas con ART.",
      "Mide el stock de empleadores en los tramos de 1 a 50 trabajadores, no cierres o quiebras. Una empresa que supera 50 sale del universo y una que reduce su nómina a ese tramo entra; la serie no distingue esos cruces de altas o bajas de cobertura.",
      "El equivalente por el lado de la ex Administración Federal de Ingresos Públicos (AFIP, actual ARCA) —la base de empleadores del Observatorio de Empleo y Dinámica Empresarial— dejaría ver el universo tributario completo, pero se publica una vez por año y con más de un año de rezago, así que no sirve para seguir el mandato mes a mes.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización dentro de la dimensión. Si el cuadro 4.2 deja de traer alguno de los siete tramos, el colector falla en voz alta en vez de publicar una suma incompleta.",
    revisiones: "La SRT reemite el archivo entero cada mes y la serie se relee completa en cada corrida, así que las revisiones hacia atrás entran solas.",
    cambios: [
      { fecha: "2026-09-08", cambio: "Se corrigen inferencias sobre cierres y trayectorias individuales que las series agregadas no identifican. Sin cambios en datos, signo, pesos ni cálculo.", adr: "0279" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social como nivel desestacionalizado base-100 (antes puntuaba por variación mensual de la serie original, dominada por estacionalidad)." },
      { fecha: "2026-08-21", cambio: "Pasa a medir lo que su nombre promete: empleadores activos de pequeñas y medianas empresas (PyME) de la Superintendencia de Riesgos del Trabajo (SRT), en lugar del índice de producción industrial (IPI) manufacturero del Instituto Nacional de Estadística y Censos (INDEC), que era una aproximación declarada por producción industrial. El componente pasa de 97,4 a 93,8 — la producción había recuperado más que el número de empresas. El rótulo público pasa de «Actividad industrial (IPI)» a «Empleadores PyME activos» y el tope de frescura sube de 140 a 165 días.", adr: "0218" },
      { fecha: "2026-10-27", cambio: "Sale de la dimensión de empleo por decisión de la reunión del 26 de octubre de 2026. Los empleadores con cobertura de ART no incluyen a los inscriptos sin personal a cargo, que es lo que se quería observar, y no hay una serie pública del padrón de la Agencia de Recaudación y Control Aduanero (ARCA) que lo reemplace. Se sigue relevando como archivo.", adr: "0383" },
    ],
  },

  trabajo_independiente: {
    tipo: "indicador",
    id: "trabajo_independiente",
    cinturon: "vida_cotidiana",
    rezago: "Unos 3 meses, el mismo del cierre administrativo con que el Sistema Integrado Previsional Argentino (SIPA) publica sus series de trabajo registrado.",
    fuente: {
      organismo: "SIPA — Sistema Integrado Previsional Argentino (Secretaría de Trabajo)",
      operacion: "Series mensuales sin estacionalidad de trabajadores registrados: autónomos y monotributistas por un lado; asalariados del sector privado, del sector público y de casas particulares por el otro.",
      serie: "151.1_IPENDIETAC_2012_M_34 y _M_36 (independientes) · 151.1_AARIADOTAC_2012_M_26, _M_25 y _M_40 (asalariados) · API de datos.gob.ar",
      url: "https://www.argentina.gob.ar/trabajo/estadisticas",
      acceso: "Automático: API pública de series de tiempo.",
    },
    transformaciones: [
      "Participación: autónomos y monotributistas del régimen general sobre esas categorías más asalariados privados, públicos y de casas particulares. Se excluye el monotributo social de ambos lados del cociente.",
      "El monotributo social queda EXCLUIDO, y es la decisión que más pesa acá: su serie cae 394 mil personas en un solo mes, diciembre de 2024. Eso no es mercado de trabajo, es una decisión regulatoria sobre el propio régimen.",
      "Componente del índice: la participación rebaseada de forma INVERTIDA contra el promedio del 4º trimestre de 2023 (más peso independiente = deterioro).",
    ],
    incidenciaTexto: [
      "NO PESA: desde octubre de 2026 no aporta al índice de impacto social. Hasta entonces pertenecía a la dimensión de prospectivas de empleo.",
      "Complementa el número de empleadores con la composición del trabajo registrado; no identifica si las mismas personas pasan del empleo asalariado al independiente. Entre el 4º trimestre de 2023 y mayo de 2026 los independientes registrados crecen 6,2% mientras los asalariados caen 3,3%.",
      "Lo que costaba no excluir el monotributo social: con ese régimen adentro la participación BAJA de 22,91% a 22,05% y el indicador habría leído una reforma administrativa como una mejora del empleo. Sin él, SUBE de 19,12% a 20,60%. Las dos lecturas corresponden a universos distintos; excluir el régimen reduce el efecto del quiebre administrativo, pero no identifica trayectorias laborales individuales.",
    ],
    limitaciones: [
      "El signo es una decisión de criterio, no un hecho de la fuente. Se puntúa invertido porque un empleo que se corre del salario al trabajo por cuenta propia pierde aportes patronales, indemnización y estabilidad, aunque siga siendo registrado. La lectura contraria —emprendedorismo registrado como mejora— existe y está declarada; cambiarla es cambiar un signo y recalcular.",
      "La participación puede subir porque caen los asalariados y no porque crezcan los independientes. Por eso el informe publica las dos variaciones por separado y no sólo el cociente.",
      "Sólo ve trabajo REGISTRADO: la informalidad, que es el otro modo de salir de la relación salarial, la mide su propio componente.",
      "La exclusión del monotributo social deja fuera un régimen que sí es empleo para quien lo tiene; lo que queda afuera es su serie, por el quiebre regulatorio, no la existencia del fenómeno.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización dentro de la dimensión. Si alguna de las cinco series de SIPA no responde, el colector falla en voz alta: una participación calculada sobre un denominador incompleto sería un número plausible y equivocado.",
    revisiones: "El SIPA revisa hacia atrás con cada edición y las cinco series se releen completas en cada corrida, así que las revisiones entran solas.",
    cambios: [
      { fecha: "2026-09-08", cambio: "Se corrigen inferencias sobre cierres y trayectorias individuales que las series agregadas no identifican. Sin cambios en datos, signo, pesos ni cálculo.", adr: "0279" },
      { fecha: "2026-08-21", cambio: "Entra al índice de impacto social como la contracara del cierre de PyMEs, con 10% de la dimensión; los cinco componentes previos ceden proporcionalmente y conservan su orden relativo. El componente entra en 92,8 y el peso nominal de la dimensión no se toca.", adr: "0219" },
      { fecha: "2026-08-25", cambio: "La tarjeta declara el universo restringido que siempre usó. Decía «% del empleo registrado» y dejaba al monotributo social afuera de los dos lados del cociente. La exclusión sigue —el padrón cayó de 653 a 259 mil personas entre noviembre y diciembre de 2024 por un cambio de régimen, y con ese salto adentro el indicador daría vuelta el signo del período— pero ahora la unidad dice «sin monotributo social», la tarjeta enumera las categorías del numerador y del denominador, y publica cuánto daría con el régimen incluido (22,1% contra 20,6%). El valor no cambia.", adr: "0250" },
      { fecha: "2026-10-27", cambio: "Sale de la dimensión de empleo por decisión de la reunión del 26 de octubre de 2026: mide la composición del empleo registrado, no cuánta gente trabaja. Se sigue relevando como archivo.", adr: "0383" },
    ],
  },

  despacho_cemento: {
    tipo: "indicador",
    id: "despacho_cemento",
    cinturon: "vida_cotidiana",
    rezago: "Unos 2 meses (calendario de difusión de la construcción del Instituto Nacional de Estadística y Censos [INDEC]).",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "ISAC — Indicador Sintético de la Actividad de la Construcción, serie desestacionalizada (el nombre histórico del indicador quedó; la métrica real es el ISAC)",
      serie: "Planilla sh_isac_<año>.xls, Cuadro 1, serie desestacionalizada; identificador histórico 33.2_ISAC_SIN_EDAD_0_M_23_56",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-3-42",
      acceso: "Automático: descubre la planilla anual vigente desde la página oficial de construcción; usa el mismo lector de niveles que la historia y el componente de construcción de la inversión física.",
    },
    transformaciones: [
      "Componente del índice: el nivel desestacionalizado rebaseado a 100 = promedio del 4º trimestre de 2023.",
      "La serie original tiene un desplome estacional en diciembre que contaminaría la base: por eso la desestacionalizada.",
    ],
    incidenciaTexto: [
      "NO PESA: desde octubre de 2026 no aporta al índice de impacto social. Hasta entonces pertenecía a la dimensión de prospectivas de empleo.",
    ],
    limitaciones: [
      "Aproximación al empleo vía actividad de la construcción, no despachos de cemento reales (la serie de insumos existe aparte, como contraste).",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización dentro de la dimensión.",
    revisiones: "Serie desestacionalizada revisable por la fuente; re-descarga completa por actualización.",
    cambios: [
      { fecha: "2026-09-08", cambio: "El índice de producción industrial y el indicador sintético de la actividad de la construcción se leen de las planillas originales vigentes; tarjeta e historia absorben julio y las revisiones anteriores sin depender del atraso de la API.", adr: "0299" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social como nivel desestacionalizado base-100; el mismo día el gráfico pasó a la misma métrica del titular (antes mostraba otra serie de insumos por un alias)." },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Construcción (ISAC)» a «Construcción». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-10-27", cambio: "Sale del índice por decisión de la reunión del 26 de octubre de 2026: la construcción no es empleo y la dimensión pasa a medir la ocupación de la Encuesta Permanente de Hogares. Se sigue relevando como archivo.", adr: "0383" },
    ],
  },

  subocupacion_demandante: {
    tipo: "indicador",
    id: "subocupacion_demandante",
    cinturon: "vida_cotidiana",
    rezago: "Encuesta trimestral publicada con uno a dos trimestres de rezago.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC) — Encuesta Permanente de Hogares (EPH)",
      operacion: "EPH — tasa de subocupación demandante, valores trimestrales para el total de aglomerados urbanos relevados",
      serie: "47.2_ECTSDT_0_T_47 · API de datos.gob.ar",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-31-58",
      acceso: "Automático: API pública de series de tiempo.",
    },
    transformaciones: [
      "La tasa se toma tal como la publica el Instituto Nacional de Estadística y Censos (INDEC): el porcentaje de la POBLACIÓN ECONÓMICAMENTE ACTIVA (PEA) que trabaja menos horas de las que quisiera y además busca otro empleo. El denominador es la PEA, el mismo de la tasa de desocupación, y no el total de ocupados.",
      "Componente del índice: la tasa rebaseada de forma invertida (menos subocupación demandante = mejora) contra el 4º trimestre de 2023.",
    ],
    incidenciaTexto: [
      "NO PESA: desde octubre de 2026 no aporta al índice de impacto social. Hasta entonces pertenecía a la dimensión de prospectivas de empleo.",
    ],
    limitaciones: [
      "Mide gente que trabaja menos horas de las que quisiera y busca más, no la tenencia de múltiples empleos. Hasta agosto de 2026 el indicador se llamaba `pluriempleo`, que es otro fenómeno.",
      "Es porcentaje de la POBLACIÓN ECONÓMICAMENTE ACTIVA, no de los ocupados: así la define INDEC y así hay que compararla con la desocupación.",
      "Trimestral contra base de un trimestre: sesgo estacional chico aceptado.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización dentro de la dimensión.",
    revisiones: "La encuesta se revisa; re-descarga completa por actualización.",
    cambios: [
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social con rebase invertido base-100." },
      { fecha: "2026-08-25", cambio: "El indicador pasa a llamarse `subocupacion_demandante`. Se llamaba `pluriempleo` y medía otra cosa: la fuente siempre fue la tasa de subocupación demandante de la EPH (serie 47.2), que cuenta a quienes trabajan menos horas de las que quisieran y buscan más, no a quienes tienen más de un empleo. La unidad pasa de «%» y «% de ocupados» a «% de la PEA», que es como INDEC la calcula. El valor, la serie y el peso no cambian: cambia el nombre y la unidad declarada.", adr: "0249" },
      { fecha: "2026-08-25", cambio: "La descripción pública decía «qué porcentaje de los ocupados» y el INDEC calcula la tasa sobre la población económicamente activa. El denominador correcto queda dicho en las tres capas —descripción, transformaciones y limitaciones— y no sólo en la unidad. Ningún valor cambia: cambia de qué universo se afirma que sale el 7,5%.", adr: "0263" },
      { fecha: "2026-10-27", cambio: "Sale de la dimensión de empleo por decisión de la reunión del 26 de octubre de 2026: la dimensión pasa a medir cuánta gente trabaja (ocupación EPH). Se sigue relevando como archivo.", adr: "0383" },
    ],
  },

  inseguridad: {
    tipo: "indicador",
    id: "inseguridad",
    cinturon: "vida_cotidiana",
    rezago: "La encuesta de victimización se publica con uno a dos meses de rezago.",
    fuente: {
      organismo: "Universidad Torcuato Di Tella — Laboratorio de Investigaciones sobre Crimen, Instituciones y Políticas (LICIP) (métrica) + Ministerio de Seguridad — Sistema Nacional de Información Criminal (SNIC) (contraste)",
      operacion: "IVI — Índice de Victimización: porcentaje de hogares de 40 centros urbanos que sufrieron al menos un delito en los últimos 12 meses, denunciado o no",
      serie: "Informes mensuales del IVI (LICIP-UTDT) + serie anual del SNIC como contraste",
      url: "https://www.utdt.edu/ver_contenido.php?id_contenido=968&id_item_menu=2156",
      acceso: "Automático: los informes mensuales se descubren desde el listado de la universidad y cada uno se procesa una sola vez; el registro oficial de delitos (SNIC) se publica como serie de contraste.",
    },
    transformaciones: [
      "Componente del índice: el porcentaje de hogares víctimas, rebaseado de forma invertida (menos victimización = mejora) contra el promedio del 4º trimestre de 2023, como el resto del índice.",
      "La ventana de 12 meses de la pregunta desestacionaliza por construcción.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de seguridad. Hasta el 16 de septiembre de 2026 era el único componente y se llevaba el peso entero; desde el 16 de septiembre de 2026 comparte la dimensión con `tasa_homicidios` y `tasa_robos` (SNIC), y conserva la mayoría del peso por ser mensual y más fresco.",
      "Es complementario y no redundante con los dos componentes del SNIC: capta delito denunciado y no denunciado (cifra negra) pero no distingue TIPO de delito, que es justo lo que homicidios y robos aportan por separado.",
    ],
    limitaciones: [
      "La base son tres meses de una encuesta con error muestral de ±3 puntos: octubre y noviembre de 2023 fueron altos (34% y 33%) y diciembre bajo (28%). El promedio atenúa, pero no elimina, ese ruido.",
      "Error muestral de ±3 puntos por mes (unos 1.000 hogares) y cobertura solo urbana.",
      "La divergencia con el registro de denuncias requiere contrastar universos, períodos y error muestral: por sí sola no demuestra crecimiento del delito no denunciado.",
      "El SNIC (registro oficial de delitos) sigue apareciendo como contraste por tipo en el detalle, además de puntuar por separado como `tasa_homicidios` y `tasa_robos` desde el 16 de septiembre de 2026.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; sin componente, renormalización dentro de la dimensión.",
    revisiones: "Los informes procesados no se releen; el registro oficial de contraste se revisa hacia atrás y su serie se refresca completa.",
    cambios: [
      { fecha: "2026-11-01", cambio: "Se quita el respaldo que, si faltaba la serie de victimización, dividía la cantidad de hechos delictivos de 2023 por el porcentaje de hogares víctimas (unidades incompatibles). Si falta la serie, el componente queda sin dato y el índice reparte su peso, como con cualquier otro componente.", adr: "0416" },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social vía el registro anual de delitos, invertido, con base 2023." },
      { fecha: "2026-07-04", cambio: "La métrica pasa a la encuesta mensual de victimización (con la base declarada en enero de 2024); el registro de denuncias queda como serie de contraste." },
      { fecha: "2026-09-08", cambio: "Se actualiza el portal de descubrimiento y se admiten enlaces relativos a PDF; se recupera julio de 2026 y se explicita el límite del contraste con denuncias.", adr: "0273" },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Victimización (IVI)» a «Victimización». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-09-16", cambio: "El desglose del SNIC por tipo de delito (homicidios, robos, hurtos, etc.), que se descargaba pero se quedaba en el snapshot interno del colector, se suma al contraste SNIC del detalle. Se restituyen Amenazas y Lesiones dolosas a la lista de tipos conservados.", adr: "0325,0324" },
      { fecha: "2026-09-16", cambio: "Se revierte la decisión anterior: el argumento de que el SNIC «es anual, no puede puntuar en un tablero mensual» era falso — el snapshot ya tenía cinco indicadores vigentes con 243-244 días de rezago del dato. Entran `tasa_homicidios` y `tasa_robos` como componentes propios de la dimensión de seguridad, con la `tasa_hechos` que el SNIC ya calcula. El peso interno de este indicador baja de 100% a 59,5% (2,68% del índice de impacto social).", adr: "0327,0324,0325" },
      { fecha: "2026-10-28", cambio: "La base pasa de enero de 2024 al promedio del 4º trimestre de 2023, como el resto del índice de impacto social. Enero de 2024 se usaba porque no se tenían los informes de 2023; se recuperaron en septiembre. Con el dato de julio de 2026 el componente pasa de 104,8 a 115,6.", adr: "0393" },
    ],
  },

  tasa_homicidios: {
    tipo: "indicador",
    id: "tasa_homicidios",
    cinturon: "vida_cotidiana",
    rezago: "ANUAL, con unos 8,5 meses de rezago desde el cierre del año: la planilla del año N aparece bien entrado N+1 (el de 2025 se verificó disponible el 16 de septiembre de 2026). Mismo ciclo que `iaf_transferencias`/`velocidad_resolucion`, que también son anuales con `fecha_dato` al 31 de diciembre.",
    fuente: {
      organismo: "SNIC — Sistema Nacional de Información Criminal, Ministerio de Seguridad",
      operacion: "Homicidios dolosos, tasa cada 100.000 habitantes YA CALCULADA por la fuente (columna `tasa_hechos` de snic-pais.csv, filtrada por `codigo_delito_snic_nombre = \"Homicidios dolosos\"`). No se reconstruye con población propia.",
      serie: "snic-pais.csv, serie oficial 2000-2025 (26 años)",
      url: "https://cloud-snic.minseg.gob.ar/Bases/SNIC/snic-pais.csv",
      acceso: "Automático: planilla pública sin credenciales. Con store persistente en `data/vida/snic_serie.json`: el host cae por días enteros y cada refresco exitoso pisa la serie completa porque la fuente revisa retroactivamente.",
    },
    transformaciones: [
      "Ninguna sobre el dato: la tasa cada 100.000 habitantes la calcula el SNIC.",
      "Componente del índice: la tasa rebaseada de forma invertida (menos homicidios = mejora) contra la MEDIANA de los 26 años de la serie (5,76), no contra un año puntual — corregido tras revisión adversarial (ver «Ancla» abajo).",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de seguridad.",
      "Entra junto con `tasa_robos`, revirtiendo la decisión anterior: el argumento de que el SNIC «es anual, no puede puntuar en un tablero mensual» es falso — cinco indicadores del snapshot vigente puntúan con 243-244 días de rezago del dato (`velocidad_resolucion`, `iaf_transferencias`, `protocolo_antipiquetes`, `informalidad`, `subocupacion_demandante`).",
      "Es complementario a `inseguridad` (IVI), no redundante: el IVI es mensual y capta delito denunciado y no denunciado pero no distingue TIPO; el homicidio es el tipo de delito con MENOS subregistro de todo el desglose —hay un cuerpo, así que casi no depende de que alguien denuncie—, lo que compensa su rezago y justifica que pese más que `tasa_robos` dentro de la dimensión.",
      "Ancla, CORREGIDA: el ADR original anclaba contra el propio 2023 (4,32 cada 100.000) afirmando que caía «cerca de la mediana» de los 26 años (alrededor de 5,7). Medido, 4,32 está en el PERCENTIL 11 de la serie —25% por debajo de la mediana—, no cerca de ella, y anclar contra un año puntual elegido es la convención circular que `procedencia_anclas.py` existe para contar. Se ancla ahora contra la MEDIANA de los 26 años (5,76) en vez de un año, sin cambiar el resto del mecanismo.",
    ],
    limitaciones: [
      "Anual con unos 8,5 meses de rezago: el color de esta tarjeta puede describir un año que ya terminó hace tiempo. El tope de frescura (560 días) lo declara así en vez de marcarlo como atrasado todos los meses.",
      "Es un registro de hechos conocidos por la Justicia o la policía, no una encuesta: cambios en la persecución penal o en el registro administrativo pueden mover la tasa sin que cambie la violencia real, aunque el homicidio es el delito con menor margen para ese efecto.",
      "La serie es NACIONAL: no distingue provincias ni tipos de arma, vínculo o contexto del hecho.",
    ],
    faltantes: "Con el host de cloud-snic caído, la serie sale del store persistente (`data/vida/snic_serie.json`) con su fecha de último refresco declarada; sin componente, renormalización dentro de la dimensión de seguridad.",
    revisiones: "La planilla oficial se revisa retroactivamente y cada refresco exitoso pisa la serie completa (mismo criterio que `inseguridad_snic`).",
    cambios: [
      { fecha: "2026-10-28", cambio: "El texto del aporte dice que la base es la mediana de la serie 2000-2025, no fines de 2023, como ya era el cálculo. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-09-15", cambio: "Homicidios se conserva por NOMBRE en `tipos_principales`, dentro del desglose SNIC que sólo alimenta el contraste de `inseguridad` — no puntúa.", adr: "0324" },
      { fecha: "2026-09-16", cambio: "Se revierte la decisión anterior: entra a puntuar como indicador propio de la dimensión de seguridad, con la `tasa_hechos` que el SNIC ya calcula. 25,5% interno de la dimensión (1,15% del índice de impacto social).", adr: "0327,0324,0325" },
      { fecha: "2026-09-16", cambio: "Corrección post-merge (revisión adversarial): el ancla pasa de «el propio 2023» a la mediana de los 26 años — la afirmación de que 2023 caía «cerca de la mediana» era falsa (percentil 11, no cerca de 50)." },
    ],
  },

  tasa_robos: {
    tipo: "indicador",
    id: "tasa_robos",
    cinturon: "vida_cotidiana",
    rezago: "ANUAL, unos 8,5 meses de rezago. Ver `tasa_homicidios`: mismo ciclo, mismo tope de 560 días.",
    fuente: {
      organismo: "SNIC — Sistema Nacional de Información Criminal, Ministerio de Seguridad",
      operacion: "Robos que excluyen los agravados por el resultado de lesiones o muertes, tasa cada 100.000 habitantes YA CALCULADA por la fuente (columna `tasa_hechos`, filtrada por `codigo_delito_snic_nombre = \"Robos (excluye los agravados por el resultado de lesiones y/o muertes)\"`).",
      serie: "snic-pais.csv, serie oficial 2000-2025 (26 años)",
      url: "https://cloud-snic.minseg.gob.ar/Bases/SNIC/snic-pais.csv",
      acceso: "Automático: mismo store persistente que `tasa_homicidios`.",
    },
    transformaciones: [
      "Ninguna sobre el dato: la tasa la calcula el SNIC.",
      "Componente del índice: la tasa rebaseada de forma invertida contra la MEDIANA de los 26 años de la serie (925,1), no contra un año puntual — mismo mecanismo corregido que `tasa_homicidios`.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de seguridad.",
      "«Robo» es el término del SNIC más cercano a lo que Juan pidió como «rapiña»: se distingue del hurto justamente por la violencia o intimidación sobre la víctima.",
      "Pesa menos que `tasa_homicidios` dentro de la dimensión (15% contra 25,5%) porque depende de que la víctima denuncie —a diferencia del homicidio— y porque tiene una limitación de calidad propia declarada abajo.",
      "Ancla, CORREGIDA: el ADR original anclaba contra el propio 2023 (985,1), que cae en el PERCENTIL 69 de los 26 años —por encima de la mediana—, sesgando el semáforo hacia el verde. Se ancla ahora contra la MEDIANA de la serie (925,1), igual criterio que `tasa_homicidios`.",
    ],
    limitaciones: [
      "Depende de la denuncia: a diferencia del homicidio, un robo no denunciado no entra a esta serie. El IVI (`inseguridad`) es el componente del cinturón que sí capta la cifra negra, y por eso pesa más en la dimensión.",
      "LA CAÍDA DE 2025 NO ESTÁ EXPLICADA, Y EL COLOR VERDE DE ESTA CARD DESCANSA SOBRE ELLA. La tasa cae de 1.002,8 (2024) a 778,1 (2025), −22,4% en un año sin pandemia ni evento público conocido que lo justifique. El patrón es sospechoso: Hurtos —el otro delito contra la propiedad de bajo subregistro relativo— cae en proporción similar (805,2 → 665,1, −17,4% el mismo año), mientras que Robos agravados por el resultado de lesiones o muertes SUBE 45,5% (12,3 → 17,9). Una baja real y pareja del delito violento no explica que la categoría más grave se mueva en sentido contrario a las dos más leves. Es compatible con reporte incompleto de alguna jurisdicción al cierre de 2025; no se pudo confirmar ni descartar contra ningún informe metodológico público del SNIC. Se publica el dato oficial vigente con esta limitación declarada, no se lo corrige ni se lo omite — pero el lector de la tarjeta, no sólo el de esta ficha, tiene que poder verla.",
      "Anual con unos 8,5 meses de rezago, igual que `tasa_homicidios`.",
      "Serie NACIONAL, sin apertura provincial ni por modalidad (arma, vía pública, vivienda).",
    ],
    faltantes: "Mismo store persistente que `tasa_homicidios`; sin componente, renormalización dentro de la dimensión de seguridad.",
    revisiones: "La planilla oficial se revisa retroactivamente y cada refresco exitoso pisa la serie completa.",
    cambios: [
      { fecha: "2026-10-28", cambio: "El texto del aporte dice que la base es la mediana de la serie 2000-2025, no fines de 2023, como ya era el cálculo. No cambia el puntaje.", adr: "0396" },
      { fecha: "2026-09-15", cambio: "Robos se conserva por NOMBRE en `tipos_principales`, sólo como contraste de `inseguridad` — no puntúa.", adr: "0324,0325" },
      { fecha: "2026-09-16", cambio: "Se revierte la decisión anterior: entra a puntuar como indicador propio de la dimensión de seguridad, con la `tasa_hechos` que el SNIC ya calcula, y con la limitación de la caída de 2025 declarada en la ficha. 15% interno de la dimensión (0,68% del índice de impacto social).", adr: "0327,0324,0325" },
      { fecha: "2026-09-16", cambio: "Corrección post-merge (revisión adversarial): el ancla pasa de «el propio 2023» (percentil 69, sesgaba a verde) a la mediana de los 26 años." },
      { fecha: "2026-09-24", cambio: "La tarjeta pasa a llamarse «Tasa de robos (rapiñas)», como lo nombra el equipo. Mide lo mismo." },
    ],
  },

  icc_utdt: {
    tipo: "indicador",
    id: "icc_utdt",
    cinturon: "vida_cotidiana",
    rezago: "Semanas: la universidad publica el índice del mes durante el mes siguiente.",
    fuente: {
      organismo: "Universidad Torcuato Di Tella — Centro de Investigación en Finanzas",
      operacion: "ICC — Índice de Confianza del Consumidor, serie histórica nacional",
      url: "https://www.utdt.edu/ver_contenido.php?id_contenido=8513&id_item_menu=16458",
      acceso: "Automático: se descubre la planilla más reciente desde el listado de la universidad y se lee la serie completa.",
    },
    transformaciones: [
      "YA NO puntúa: hasta el 15 de septiembre de 2026 era componente del índice de impacto social (ICC rebaseado a 100 = promedio del 4º trimestre de 2023). Salió del cálculo y `validacion_externa.py` lee su serie cruda, sin rebasear acá.",
    ],
    incidenciaTexto: [
      "No integra el índice de impacto social. Pertenecía a la dimensión de confianza y percepción hasta el 15 de septiembre de 2026; con `sentimiento_digital` suspendido desde el 25 de agosto de 2026, esa dimensión se quedó sin ningún componente activo y su peso nominal se redistribuye entre las cinco dimensiones restantes, según la tabla de pesos vigente del índice.",
    ],
    dobleUso: "Un indicador no puede ser componente y juez del mismo índice (la misma regla que sacó al Índice Líder del índice macroeconómico en julio de 2026). Por eso el ICC dejó de componer el índice de impacto social y pasó a ser su ANCLA de validación externa: se contrasta el índice de impacto social completo contra el ICC en niveles y diferencias. El antiguo cinturón espíritu de época quedó fuera del tablero.",
    limitaciones: [
      "Mide percepción y ánimo, no condiciones materiales: la correlación contra el índice de impacto social es discriminante (¿la percepción sigue a las condiciones materiales?), no una confirmación de que el índice deba parecerse al ICC.",
      "Depende del formato de publicación de la universidad: un cambio en el listado o la planilla interrumpe la lectura hasta adaptarla.",
    ],
    faltantes: "Se mantiene el último valor publicado como desactualizado; ya no participa de ninguna renormalización del índice de impacto social.",
    revisiones: "La planilla oficial trae la serie completa en cada descarga y adopta las revisiones de la fuente.",
    cambios: [
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social base-100 con 50% interno de su dimensión." },
      { fecha: "2026-07-04", cambio: "Cede cinco puntos de peso interno al sentimiento digital, que mide lo mismo por conducta de búsqueda." },
      { fecha: "2026-08-25", cambio: "Se publica la columna del total NACIONAL del cuadro de la Universidad Torcuato Di Tella (UTDT), ubicada por su encabezado. Hasta acá se leía la columna 1 por posición, que es `ICC Capital`: el tablero mostró el índice de la Ciudad de Buenos Aires rotulado como nacional (39,87 contra 40,23 en el corte auditado). Card y serie leían la misma columna equivocada, así que coincidían entre sí. La serie del cinturón se reconstruyó con la nacional, disponible desde marzo de 2001.", adr: "0242" },
      { fecha: "2026-09-15", cambio: "El rótulo de la tarjeta pasa de «Confianza del consumidor (ICC)» a «Confianza del consumidor». No cambia el cálculo ni la ficha — sólo se saca del rótulo la sigla interna.", adr: "0311" },
      { fecha: "2026-09-15", cambio: "Sale de la tabla de dimensiones del índice de impacto social y pasa a ancla de validación externa del índice. La dimensión de confianza y percepción queda sin componente activo; su peso se redistribuye entre las otras cinco.", adr: "0314" },
    ],
  },

  sentimiento_digital: {
    tipo: "indicador",
    id: "sentimiento_digital",
    cinturon: "vida_cotidiana",
    rezago: "Hasta un mes: el mes en curso se descarta por incompleto y se publica el último mes cerrado.",
    fuente: {
      organismo: "Google Trends (fuente no oficial)",
      operacion: "Interés de búsqueda en Argentina de una canasta de seis términos: inflación, precios, dólar, empleo, inseguridad y corrupción",
      url: "https://trends.google.com/",
      acceso: "Automático: una consulta por término sobre la misma ventana fija (2021 en adelante). Cada término se reemplaza entero cuando su propia descarga es sana; el que falla conserva su serie anterior.",
    },
    transformaciones: [
      "Cada término se compara contra su propio 4º trimestre de 2023 dentro de su propia consulta: la fuente normaliza cada consulta por un factor único, que se cancela en ese cociente. Por eso seis consultas distintas se promedian sin necesidad de un término de anclaje.",
      "La canasta es el promedio simple de los seis: peso igual y declarado. El promedio de los valores crudos que se usaba antes pesaba por volumen de búsqueda, y ese reparto no lo eligió nadie.",
      "Componente del índice: la canasta rebaseada de forma invertida (más búsquedas de urgencia = peor) contra el promedio del 4º trimestre de 2023.",
      "Sólo se publican los meses en los que están los seis términos: una canasta que cambia de composición mes a mes mueve el número por composición y no por búsquedas.",
    ],
    incidenciaTexto: [
      "NO PESA: está suspendido desde agosto de 2026 y no aporta al índice de impacto social. Su peso de diseño era chico, acorde a un constructo blando, y lo absorbió el Índice de Confianza del Consumidor, que pasó a ser el único componente de la dimensión de confianza y percepción.",
      "La tarjeta y el gráfico publican el mismo número: el último mes cerrado de la canasta.",
    ],
    dobleUso: "Hasta julio de 2026 integró además el cinturón espíritu de época con fórmula de tensión propia; ese cinturón quedó acotado a la intención migratoria y la lectura duplicada se sigue registrando como seguimiento interno, sin publicarse ni puntuar.",
    limitaciones: [
      "Mide atención, no sentimiento: una noticia dispara búsquedas sin que cambie el bolsillo.",
      "«Corrupción» es un proxy de saliencia de escándalo, no de urgencia del hogar: un pico suyo se lee como que se habla de un caso, no como que empeoró el bolsillo.",
      "Un término de mucho volumen aplasta a uno de poco cuando comparten consulta —la fuente redondea a entero—, y por eso se consulta uno por vez. Con la canasta de cuatro términos anterior, «inseguridad» quedaba reducida a ceros y unos.",
      "La canasta entera está por debajo de su base: el componente queda recortado en el techo de 140 en buena parte de los meses recientes, así que su movimiento no se refleja completo en el índice.",
      "Fuente no oficial con límites de consulta: si el servicio restringe el acceso, cada término continúa desde el archivo propio.",
    ],
    faltantes: "Con la fuente caída, cada término conserva su última serie buena y la canasta llega hasta el último mes en que están los seis; la tarjeta mantiene el último valor como desactualizado.",
    revisiones: "Reemplazo total de la serie de cada término en cada descarga sana; la fuente no revisa datos propiamente.",
    cambios: [
      { fecha: "2026-07-03", cambio: "Declarado indicador de contexto: la ventana de tres meses no permitía línea de base 2023." },
      { fecha: "2026-07-04", cambio: "Pasa a componente puntuable tras un banco de pruebas empírico: la canasta de ventana fija con cociente interno resultó estable entre actualizaciones y consistente con la inflación." },
      { fecha: "2026-08-21", cambio: "La canasta pasa a seis términos con peso igual —entran dólar, empleo y corrupción, y sale trabajo, cuyas búsquedas asociadas son derecho laboral, un plan social, el feriado y la tarea escolar—. Cada término se consulta por separado y se compara contra su propia base, lo que reemplaza al promedio crudo, que pesaba por volumen de búsqueda. La tarjeta deja de ser un pulso aparte y publica el mismo último mes cerrado que el gráfico.", adr: "0222" },
      { fecha: "2026-08-25", cambio: "Sale del índice de impacto social. El volumen de búsquedas mide atención y la atención no tiene signo: buscar «inflación» no dice si a uno le preocupa o le conviene. La validación externa lo contradice en cuatro cortes —r = −0,788 contra Ipsos post-base, −0,126 en niveles y +0,082 en cambios contra el Índice de Confianza del Consumidor (ICC) de la Universidad Torcuato Di Tella (UTDT) en 59 meses, y 34 de 42 ventanas móviles de 18 meses con el signo opuesto—. Libera su 18,18% de la dimensión de percepción, que queda con el ICC como único componente. Se sigue relevando. El reingreso exige términos predeclarados y validación fuera de muestra.", adr: "0248" },
      { fecha: "2026-09-15", cambio: "El ICC —el otro componente de la dimensión de percepción— sale también del índice de impacto social y pasa a ancla de validación externa. La dimensión queda sin ningún componente activo: `sentimiento_digital` sigue suspendido y no hay nadie más declarado ahí. Su peso nominal se redistribuye entre las otras cinco dimensiones.", adr: "0314" },
    ],
  },

  motorizacion_total: {
    tipo: "indicador",
    id: "motorizacion_total",
    cinturon: "vida_cotidiana",
    rezago: "Menos de un mes: el registro publica cada mes en los primeros días del siguiente. Se toma el último mes calendario completo.",
    fuente: {
      organismo: "DNRPA — Dirección Nacional de los Registros Nacionales de la Propiedad del Automotor y de Créditos Prendarios (unidades) e Instituto Nacional de Estadística y Censos (INDEC: población)",
      operacion: "Inscripciones iniciales de automotores y de motovehículos (0 kilómetro), por mes y jurisdicción del registro seccional, sumadas y divididas por la población urbana total proyectada del INDEC.",
      serie: "Estadística de trámites de automotores (desde enero de 2000) y de motovehículos (desde enero de 2007)",
      url: "https://datos.jus.gob.ar/dataset/estadistica-de-tramites-de-automotores",
      acceso: "Automático: planilla abierta sin credenciales. La dirección de descarga lleva el período adentro y cambia todos los meses, así que se descubre por catálogo en cada corrida en lugar de fijarse.",
    },
    transformaciones: [
      "Se suman las unidades de los dos registros —autos y motos— y se toma el acumulado móvil de 12 meses. La estacionalidad del flujo crudo es fuerte en los dos (enero pesa 1,36 veces el mes promedio en autos, y en motos duplica a junio), de modo que contra una base fija mediría calendario además de poder de compra.",
      "Pasaje a per cápita con la población urbana total proyectada del INDEC, interpolada a meses desde su serie trimestral.",
      "Componente del índice: el resultado rebaseado a 100 = promedio del 4º trimestre de 2023 (menos vehículos por habitante = deterioro).",
      "Se excluye Tierra del Fuego de las dos series. La provincia inscribió unas 29.000 motos en un solo año contra menos de 900 en cada uno de los dos anteriores, concentradas en ocho meses: es un movimiento registral de su régimen de promoción industrial, no compras de hogares fueguinos. La exclusión se aplica a la provincia entera y a toda la serie, porque recortar sólo los meses anómalos exigiría un umbral, y cualquier umbral que atrape una carga fiscal también atrapa un mes de cuarentena.",
      "Es el único componente EXENTO del techo de recorte de 140 que rige para el resto del índice. Con un peso efectivo de 0,89%, si llegara a 170 aportaría 0,27 puntos del índice por encima de ese techo: la compensación ya queda acotada por el peso. Y contra una base tomada en el 4º trimestre de 2023 —el fondo del congelamiento previo a la devaluación— el nivel 140 no marca un valor extremo: dos tercios de los meses de la década anterior lo habrían superado.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo.",
      "Mide el flujo total de patentamientos de vehículos 0 kilómetro por habitante. El total y su composición no identifican hogares: primeras compras, reposición, compras de empresas y sustitución entre autos y motos pueden coexistir. Una suba del total no demuestra por sí sola mayor acceso de hogares ni descarta sustitución descendente.",
      "La composición se publica junto al color: cuántos autos y cuántas motos hay detrás del total, y qué proporción de lo que se patenta son motos contra la proporción del arranque del mandato.",
      "Se agrega el ratio motos/autos (no motos/total) como control pedido por Juan: sirve para leer si la motorización sube porque se compran más autos o porque se baja a la moto, algo que la participación de motos sobre el TOTAL no distingue de un total que crece parejo en las dos patas. El ratio puntúa como indicador propio (`ratio_motos_autos`), con tarjeta y ficha aparte; esta ficha sólo explica por qué se agregó.",
    ],
    limitaciones: [
      "Es un FLUJO de altas, no el parque circulante: cuenta los vehículos que se incorporan, no los que hay. Un hogar que conserva el auto que ya tenía no aparece.",
      "Cuenta unidades, no gama ni precio: un auto de entrada de gama y uno caro se registran igual, y una moto pesa lo mismo que un auto en la suma. El registro no publica cilindrada ni valor, así que separar gamas exigiría otra fuente.",
      "Es una compra financiada: responde tanto al crédito prendario y a las condiciones de importación como al ingreso de los hogares. No distingue un hogar que puede más de un hogar que consigue cuota.",
      "La composición no es neutral, y el indicador no la puntúa. Los índices de pobreza multidimensional de referencia tratan al automóvil como un activo cuya sola tenencia saca al hogar de la privación, y a la motocicleta como un activo menor; los índices de riqueza que estiman el peso de cada bien en vez de suponerlo le asignan a la moto alrededor de un quinto del peso del auto. La escalera de activos existe y tiene peldaños. Un total creciente con mayor participación de motos describe un cambio agregado de composición, no prueba trayectorias de hogares. El color refleja el flujo por habitante frente a la referencia, no el bienestar de los compradores.",
      "Una suba del total puede venir de precios relativos y no de ingreso. El precio de adquirir un vehículo cayó en términos reales mientras el del transporte público más que se duplicó, así que parte de la motorización es un desplazamiento forzado desde el colectivo y no una mejora del bolsillo. El componente no separa esos dos motores.",
      "La inscripción es del registro seccional donde se hace el trámite, que no siempre coincide con dónde vive el comprador — la apertura por jurisdicción sirve para composición, no para geografía del consumo.",
      "Es un proxy de consumo durable, no de bienestar general.",
    ],
    faltantes: "El colector levanta excepción ante cualquier cambio de forma de la fuente —una columna que falta, un mes a medio cargar, una jurisdicción que cambia de nombre— en vez de publicar una serie recortada. Con la fuente caída, la tarjeta mantiene el último valor como desactualizado y la serie conserva sus puntos anteriores.",
    revisiones: "Los dos archivos publican su histórico completo y se releen enteros en cada corrida, así que una corrección de la fuente se incorpora sola.",
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Consumo». Su peso interno pasa de 3,09% a 10,98%; su peso en el índice no cambia (0,87%).", adr: "0373" },
      { fecha: "2026-09-08", cambio: "Se limita la interpretación al flujo y la composición de patentamientos. El registro no identifica primeras compras ni transiciones entre vehículos de un mismo hogar. No cambian el cálculo, el peso ni la serie." },
      { fecha: "2026-07-03", cambio: "Entra al índice de impacto social el patentamiento de motos con rebase simple del flujo mensual; el mismo día pasa al acumulado móvil de 12 meses por la estacionalidad." },
      { fecha: "2026-07-04", cambio: "Se aplica al componente de motos el techo de recorte 140 y su peso interno baja de 10% a 5%." },
      { fecha: "2026-08-21", cambio: "Entra el patentamiento de autos como componente espejo, con el mismo peso y la misma transformación que motos.", adr: "0223" },
      { fecha: "2026-08-21", cambio: "Los dos vehículos se funden en la motorización total per cápita, que toma el peso combinado de ambos; autos y motos dejan de ser tarjetas y pasan a explicar el color desde adentro. La decisión original atribuyó al total la capacidad de distinguir acceso de descenso de categoría; esa interpretación se rectificó el 8 de septiembre de 2026 porque el registro no identifica trayectorias de hogares. Con el cambio, el componente deja de estar apoyado contra el techo de recorte —del que queda exento— y vuelve a moverse con la fuente. La fuente de motos pasa de la cámara al registro, que es lo único que permite excluir el movimiento registral de Tierra del Fuego.", adr: "0224" },
      { fecha: "2026-09-15", cambio: "Se agrega el ratio motos/autos a la composición publicada, pedido explícito de Juan como control de lectura. No cambia el puntaje, el peso ni la tarjeta: es una magnitud más dentro de la misma matriz.", adr: "0323" },
      { fecha: "2026-09-16", cambio: "Se revierte la decisión anterior: el ratio deja de ser una magnitud colgada de esta tarjeta y pasa a puntuar como indicador propio (`ratio_motos_autos`), con 2,5% de la dimensión de ingresos y consumo cedido proporcionalmente por los siete componentes que ya había. No cambia el cálculo ni el peso de ESTE indicador.", adr: "0328,0323" },
      { fecha: "2026-12-18", cambio: "Vuelve a su peso de antes del 12 de diciembre: la nafta y la luz por habitante, que habían entrado a «Consumo» con 10% cada una, salen del índice hasta acordar con qué peso entran. Entre el 12 y el 18 de diciembre de 2026 el seguimiento diario las incluyó.", adr: "0450" },
    ],
  },

  consumo_naftas: {
    tipo: "indicador",
    id: "consumo_naftas",
    cinturon: "vida_cotidiana",
    desde: "2026-12",
    rezago: "Unos 45 días: la Secretaría de Energía publica las ventas de cada mes a mediados del segundo mes siguiente. Medido el 28 de diciembre de 2026, el último dato era octubre.",
    fuente: {
      organismo: "Secretaría de Energía (ventas al mercado interno) e Instituto Nacional de Estadística y Censos (INDEC: población)",
      operacion: "Ventas al mercado interno de naftas de producción nacional, en miles de metros cúbicos por mes, divididas por la población urbana total proyectada del INDEC.",
      serie: "Ventas al Mercado Interno de Producción Nacional, base 1994, valores mensuales (desde 1994)",
      url: "https://infra.datos.gob.ar/catalog/sspm/dataset/38/distribution/38.3/download/ventas-al-mercado-interno-produccion-nacional-base-1994-valores-mensuales.csv",
      acceso: "Automático: el colector de consumo baja el archivo del catálogo de datos.gob.ar y lo guarda; el componente se arma con esa serie guardada.",
    },
    transformaciones: [
      "Acumulado móvil de 12 meses, que saca la estación (vacaciones de verano, fin de año).",
      "Pasaje a litros por habitante con la población urbana total proyectada del INDEC, interpolada a meses: la misma serie que usa la motorización.",
      "Componente del índice: el resultado rebaseado a 100 = promedio del 4º trimestre de 2023 (menos litros por habitante = deterioro). Rige el techo de recorte de 140, como en el resto del índice.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo, junto a la motorización: ésta mide cuántos vehículos se compran y la nafta cuánto se los usa.",
      "Entra con 10% del peso de la dimensión sin cambiar el peso de la dimensión en el índice (decisión de diciembre de 2026). Su peso en el índice está en la tabla de composición.",
    ],
    limitaciones: [
      "Incluye flotas de empresas, taxis y aplicaciones, y deja afuera las naftas importadas: es un proxy del consumo de los hogares, no una medición directa.",
      "Responde al precio relativo de la nafta frente al GNC y al transporte público, no sólo al ingreso: una suba del litro puede bajar el consumo sin que los hogares estén peor, y una suba del boleto puede subirlo.",
      "Es un volumen, no un gasto: no dice cuánto pesa la nafta en el presupuesto del hogar.",
    ],
    faltantes: "Si la serie guardada no llega a la base o tiene un hueco en el último año, el componente queda sin dato y la tarjeta mantiene el último valor como desactualizado.",
    revisiones: "El archivo trae la historia completa y se relee entero en cada corrida, así que una corrección de la fuente se incorpora sola.",
    cambios: [
      { fecha: "2026-12-28", cambio: "Entra al índice de impacto social, en la dimensión de consumo, con 10% de la dimensión, desde el informe de diciembre de 2026: no se aplica a los meses ya publicados. Antes había entrado entre el 12 y el 18 de diciembre en el seguimiento diario. Hasta esta fecha era un ancla del panel de validación externa; la reemplaza el GNC.", adr: "0459" },
    ],
  },

  consumo_electricidad: {
    tipo: "indicador",
    id: "consumo_electricidad",
    cinturon: "vida_cotidiana",
    desde: "2026-12",
    rezago: "Entre 45 y 90 días: la Compañía Administradora del Mercado Mayorista Eléctrico (CAMMESA) publica la demanda de cada mes durante el mes siguiente y datos.gob.ar la replica después, a veces con un mes más de demora. Medido el 28 de diciembre de 2026, el último dato era septiembre.",
    fuente: {
      organismo: "Compañía Administradora del Mercado Mayorista Eléctrico (CAMMESA: demanda residencial) e Instituto Nacional de Estadística y Censos (INDEC: población)",
      operacion: "Demanda eléctrica de las distribuidoras en la categoría residencial, en GWh por mes, dividida por la población urbana total proyectada del INDEC.",
      serie: "Demanda de electricidad, datos mensuales (desde 2005)",
      url: "https://infra.datos.gob.ar/catalog/sspm/dataset/367/distribution/367.3/download/demanda-de-electricidad-datos-mensuales.csv",
      acceso: "Automático: el colector de consumo baja el archivo del catálogo de datos.gob.ar y lo guarda; el componente se arma con esa serie guardada.",
    },
    transformaciones: [
      "Acumulado móvil de 12 meses: la demanda de enero y de julio es casi el doble que la de octubre, así que contra una base fija mediría el calendario.",
      "Pasaje a kWh por habitante con la población urbana total proyectada del INDEC, interpolada a meses.",
      "Componente del índice: el resultado rebaseado a 100 = promedio del 4º trimestre de 2023 (menos kWh por habitante = deterioro). Rige el techo de recorte de 140.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo: es el uso de un servicio básico medido en volumen físico, sin deflactor.",
      "Entra con 10% del peso de la dimensión sin cambiar el peso de la dimensión en el índice (decisión de diciembre de 2026). Su peso en el índice está en la tabla de composición.",
    ],
    limitaciones: [
      "Depende del clima. La ventana de doce meses saca la estación y amortigua un mes de calor o de frío, pero no un año entero más caluroso o más frío que otro.",
      "Responde a la tarifa además del ingreso: cuando sube la luz, los hogares ahorran consumo. Eso es una pérdida de bienestar, pero también puede ser eficiencia (equipos nuevos, iluminación LED), que el dato no separa.",
      "La categoría residencial es la de las distribuidoras y puede incluir pequeños comercios en vivienda.",
    ],
    faltantes: "Si la serie guardada no llega a la base o tiene un hueco en el último año, el componente queda sin dato y la tarjeta mantiene el último valor como desactualizado.",
    revisiones: "El archivo trae la historia completa y se relee entero en cada corrida, así que una corrección de la fuente se incorpora sola.",
    cambios: [
      { fecha: "2026-12-28", cambio: "Entra al índice de impacto social, en la dimensión de consumo, con 10% de la dimensión, desde el informe de diciembre de 2026: no se aplica a los meses ya publicados. Antes había entrado entre el 12 y el 18 de diciembre en el seguimiento diario. Hasta esta fecha era un ancla del panel de validación externa; la reemplaza el despacho de yerba mate.", adr: "0459" },
    ],
  },

  ratio_motos_autos: {
    tipo: "indicador",
    id: "ratio_motos_autos",
    cinturon: "vida_cotidiana",
    rezago: "Mismo calendario que `motorizacion_total`: menos de un mes, el registro publica cada mes en los primeros días del siguiente.",
    fuente: {
      organismo: "DNRPA — Dirección Nacional de los Registros Nacionales de la Propiedad del Automotor y de Créditos Prendarios",
      operacion: "Inscripciones iniciales de motovehículos dividido inscripciones iniciales de automotores (0 kilómetro), acumulado móvil de 12 meses, sin Tierra del Fuego. Mismo colector y misma descarga que `motorizacion_total`.",
      serie: "Estadística de trámites de automotores (desde enero de 2000) y de motovehículos (desde enero de 2007)",
      url: "https://datos.jus.gob.ar/dataset/estadistica-de-tramites-de-automotores",
      acceso: "Automático: planilla abierta sin credenciales, descubierto por catálogo en cada corrida.",
    },
    transformaciones: [
      "Motos acumuladas en 12 meses dividido autos acumulados en 12 meses (mismas ventanas móviles que `motorizacion_total`, para sacar la estacionalidad fuerte de los dos flujos).",
      "Componente del índice: el cociente rebaseado a 100 = promedio del 4º trimestre de 2023, INVERTIDO — más motos por cada auto es DETERIORO. La distancia a 100 se amortigua a la mitad antes de leerse en la escala de tensión (ver «Ancla y amortiguación» abajo).",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo.",
      "La polaridad es la decisión de fondo (sacar `invertido=True` en `itvc.indices_desde_series` invierte la lectura completa): `motorizacion_total` cuenta todo patentamiento como señal positiva sin distinguir de qué vehículo viene, y este ratio existe para detectar que ese crecimiento sea un corrimiento hacia la moto —el vehículo más barato— y no una mejora pareja del parque. Un total que sube mientras este ratio también sube dice que el crecimiento viene de la moto, no del auto.",
      "Es una DESCOMPOSICIÓN de `motorizacion_total`, no un control independiente: mismo colector, mismo flujo, mismas ventanas — el mismo encuadre que se corrigió para `recaudacion`/impuesto al valor agregado en el índice macroeconómico. Ese componente mide el NIVEL del flujo combinado, éste mide su COMPOSICIÓN. Su peso queda por debajo del que le toca a `motorizacion_total` en la misma dimensión.",
      "AUTO-CANCELACIÓN MEDIDA, no doble conteo: en niveles correlaciona +0,40 con `motorizacion_total`, pero en la matriz de redundancia publicada (que mide movimientos) da −0,251. El mismo boom de motos empuja a `motorizacion_total` hacia el verde y a este ratio hacia el rojo al mismo tiempo, en la misma dimensión.",
      "Ancla y amortiguación: rebaseado contra 4º trimestre de 2023 (fecha fija, como el resto del cinturón). Sin ajustar, un crecimiento del orden del 39% sobre esa base alcanza para que el índice nazca saturado en el extremo de la escala de tensión (10,58 recortado a 10,0) y deje de poder mostrar que el deterioro sigue. Se amortigua la distancia a 100 a la mitad (factor 0,5, reversible en una constante): con ese ajuste, ese mismo crecimiento da índice 86,0 (tensión 7,8, no saturada), y el componente sólo vuelve a saturar si el ratio LLEGA A DUPLICAR su base.",
    ],
    limitaciones: [
      "Hereda las limitaciones de `motorizacion_total`: es un flujo de altas (no el parque circulante), no pondera por precio ni gama, y la inscripción es del registro seccional, no necesariamente de donde vive el comprador.",
      "El registro no identifica hogares ni sus vehículos previos: un ratio que sube es compatible con sustitución (bajar de auto a moto) y con que hogares nuevos entren al mercado comprando directamente una moto. El ratio no distingue esos dos casos, sólo la composición agregada.",
      "Es un proxy de composición del consumo durable, no de bienestar general.",
      "El factor de amortiguación (0,5) es una corrección de escala, no de dato: comprime cuánto mueve la TENSIÓN mostrada un mismo cambio porcentual, no cambia el signo ni el sentido de la lectura.",
    ],
    faltantes: "Mismo colector que `motorizacion_total`: el colector levanta excepción ante cualquier cambio de forma de la fuente en vez de publicar una serie recortada. Con la fuente caída, la tarjeta mantiene el último valor como desactualizado.",
    revisiones: "Los dos archivos de la DNRPA publican su histórico completo y se releen enteros en cada corrida.",
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Consumo», junto a la motorización que descompone. Su peso interno pasa de 2,5% a 8,88%; su peso en el índice no cambia (0,7%).", adr: "0373" },
      { fecha: "2026-09-15", cambio: "Nace como magnitud colgada de la tarjeta de `motorizacion_total`: control de lectura pedido por Juan, sin puntaje propio.", adr: "0323" },
      { fecha: "2026-09-16", cambio: "Corrección post-merge (revisión adversarial): se amortigua la distancia a 100 a la mitad (factor 0,5) porque el índice nacía saturado en el extremo de la escala con apenas +38,8% de crecimiento sobre la base; se declara la auto-cancelación medida contra `motorizacion_total` (r=+0,40 en niveles, r=−0,251 en la matriz de redundancia) y se cita como precedente la corrección de encuadre de `recaudacion`.", adr: "0321" },
      { fecha: "2026-09-16", cambio: "Se revierte la decisión anterior: pasa a puntuar como indicador propio, con tarjeta, ficha y peso propios (2,5% interno de la dimensión de ingresos y consumo; ese día, 0,7% en el índice de impacto social). Polaridad confirmada por el usuario: más motos por auto es deterioro.", adr: "0328,0323" },
      { fecha: "2026-12-18", cambio: "Vuelve a su peso de antes del 12 de diciembre: la nafta y la luz por habitante, que habían entrado a «Consumo» con 10% cada una, salen del índice hasta acordar con qué peso entran. Entre el 12 y el 18 de diciembre de 2026 el seguimiento diario las incluyó.", adr: "0450" },
    ],
  },

  consumo_supermercados: {
    tipo: "indicador",
    id: "consumo_supermercados",
    cinturon: "vida_cotidiana",
    rezago: "Medido sobre las 14 publicaciones del calendario del Instituto Nacional de Estadística y Censos (INDEC) entre julio de 2025 y agosto de 2026: el mes de referencia sale entre 48 y 57 días después de terminado, con una mediana de 53, y las publicaciones se separan entre 23 y 34 días. El último punto disponible tiene entonces entre dos meses y medio y casi cuatro, según en qué parte de ese ciclo caiga la corrida. Hasta agosto de 2026 la tarjeta sumaba encima el atraso del espejo de datos.gob.ar, unas dos semanas más; desde entonces la serie sale de la planilla del propio INDEC.",
    fuente: {
      organismo: "Instituto Nacional de Estadística y Censos (INDEC)",
      operacion: "Encuesta de supermercados — ventas a precios constantes, serie desestacionalizada",
      serie: "Serie histórica de la Encuesta de supermercados (serie_supermercados.xlsx), Cuadro 1, columna «Serie desestacionalizada», enero de 2017 en adelante",
      url: "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-1-34",
      acceso: "Automático: planilla pública sin credenciales. La misma serie espejada en la API de datos.gob.ar se sigue bajando en cada corrida, pero sólo como contraste del número leído.",
    },
    transformaciones: [
      "Componente del índice: el índice de la fuente rebaseado a 100 = promedio del 4º trimestre de 2023 (más volumen comprado = mejora).",
      "Se usa la serie DESESTACIONALIZADA que publica el propio INDEC y no se la vuelve a suavizar. No es un detalle de implementación: aplanar la serie original con una media móvil de 12 meses la atrasa medio año, y ese atraso llega a invertir el signo de la relación — está medido, y es la razón por la que la regla del proyecto es tomar el ajuste estacional de la fuente antes que fabricarlo.",
      "Tampoco lleva promedio móvil de 12 meses, a diferencia de los patentamientos: esa transformación existe para sacarle el calendario a un flujo crudo, y acá el calendario ya está sacado.",
    ],
    incidenciaTexto: [
      "Pertenece a la dimensión de consumo.",
      "Es el único componente del índice que mide VOLUMEN EFECTIVAMENTE COMPRADO. Los otros dieciocho miden lo que entra al hogar (ingresos), lo que cuesta (precios), de dónde sale ese ingreso (empleo), lo que no se llega a pagar (mora), lo que se opina (percepción) o el delito sufrido. Ninguno mira lo que el hogar se llevó de la góndola.",
      "El peso surge de esa jerarquía, fijada cuando entró a la entonces dimensión de ingresos y consumo: por encima de los dos proxies de compra realizada que ya había —una proteína y la motorización, que juntos no llegaban al 8% de esa dimensión— y por debajo de las dos medidas estructurales, la brecha entre salario y canasta y el conteo de pobreza. Desde octubre de 2026 es el componente principal de la dimensión de consumo.",
    ],
    limitaciones: [
      "Cubre comercio registrado de cadenas de supermercados: no ve el almacén de barrio, la feria ni el comercio informal, que es justamente donde se refugia parte del gasto cuando el ingreso se estrecha.",
      "Tampoco ve el traslado de compras al canal mayorista y de descuento. Ese canal se mueve en sentido contrario —comprar ahí es señal de ajuste, no de holgura— y por eso no se suma a este componente; se sigue publicando aparte, en el panel de contraste externo del cinturón.",
      "«A precios constantes» significa deflactado con índices de precios del propio INDEC, así que comparte insumo con el componente de precios de los alimentos. El solapamiento está declarado.",
      "Mide cantidad vendida, no calidad de lo comprado: un carrito que cambia primera marca por segunda a igual volumen se registra igual.",
    ],
    faltantes: "El colector levanta excepción si la serie no trae los tres meses de la base del 4º trimestre de 2023, en lugar de rebasear contra lo que haya: sin base, el componente mediría contra otra cosa sin que nada avisara. Con la fuente caída, la tarjeta mantiene el último valor como desactualizado. No hay respaldo que lea el espejo: publicar desde ahí podría hacer RETROCEDER la tarjeta a un mes anterior, que es peor que no actualizarla.",
    revisiones: "La planilla trae el histórico completo en cada corrida, así que una revisión del INDEC —habituales en las series desestacionalizadas, que se recalculan al agregar meses— se incorpora sola y sin dejar huella de la versión anterior. Al publicar junio de 2026, por ejemplo, mayo pasó de 83,2 a 83,0.",
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos y éste queda en «Consumo», donde es el componente principal. Su peso interno pasa de 19,5% a 69,26%; su peso en el índice no cambia (5,47%).", adr: "0373" },
      { fecha: "2026-08-21", cambio: "Entra al índice de impacto social con 20% de la dimensión de ingresos y consumo, y los cinco componentes previos ceden proporcionalmente conservando su orden relativo. Venía de ser el ancla de validación externa del cinturón: mide condiciones materiales del hogar, así que integra el índice en vez de juzgarlo — la misma regla que había sacado a la confianza del consumidor de ese papel.", adr: "0225" },
      { fecha: "2026-08-25", cambio: "La base del índice se lee de los metadatos de la fuente en vez de escribirse a mano. La tarjeta la rotulaba «2004 = 100» y la Encuesta de Supermercados usa base 2017=100 —la serie ni siquiera tiene puntos antes de enero de 2017—. El valor y el puntaje no cambian: el rebase del cinturón es contra el 4º trimestre de 2023 y nunca usó la base de la fuente. Queda pendiente el rezago del espejo: el INDEC publicó junio de 2026 el 21 de agosto y la API de series todavía no lo refleja.", adr: "0243" },
      { fecha: "2026-08-25", cambio: "La serie deja de bajarse de la API de datos.gob.ar y sale de la planilla de serie histórica del propio INDEC (Cuadro 1, columna desestacionalizada). La API era un espejo con atraso propio y encadenaba dos rezagos: la tarjeta mostraba mayo de 2026 mientras el INDEC ya había publicado junio el día 21. Con el cambio la tarjeta pasa a junio (82,1) y el tope de rezago del gate baja de 140 a 130 días, ahora medido sobre 14 publicaciones reales del calendario del INDEC en vez de estimado. El espejo se conserva como contraste del número leído, no como fuente.", adr: "0256" },
      { fecha: "2026-12-18", cambio: "Vuelve a su peso de antes del 12 de diciembre: la nafta y la luz por habitante, que habían entrado a «Consumo» con 10% cada una, salen del índice hasta acordar con qué peso entran. Entre el 12 y el 18 de diciembre de 2026 el seguimiento diario las incluyó.", adr: "0450" },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // ITCG — índice compuesto del cinturón gestión (checklist OCDE/JRC)
  // ═══════════════════════════════════════════════════════════════════════
  itcg: {
    tipo: "indice",
    id: "itcg",
    sigla: "ITCG",
    nombreLargo: "Índice de Tensión del Cinturón de Gestión",
    cinturon: "gestion",
    resumen: "Mide si la agenda de reformas del gobierno se ejecuta, en una escala 0–100: 0 = el gobierno promete reformas pero no las ejecuta; 100 = agenda ejecutándose. Los cinco pesos de dimensión vienen del documento institucional de CiGob; los pesos internos y varias escalas son elaboración propia, documentada en cada ficha.",
    marcoConceptual: [
      "El cinturón de gestión mide la capacidad de ejecutar: el cumplimiento efectivo de la agenda de reformas (económicas, del Estado, laboral, privatizaciones, social y de orden público), no la popularidad del gobierno ni el resultado macroeconómico.",
      "El marco proviene de la «Fórmula Paramétrica para la Evaluación del Estado de Tensión — Cinturón de la Gestión» (Fundación CIGOB, julio de 2026). Los pesos de las cinco dimensiones y la estructura de la primera vienen del documento; los pesos internos de las restantes son operacionalización propia documentada.",
    ],
    seleccion: [
      "El tablero solo muestra lo que integra el índice: dos series complementarias de conflictividad (alertas de manifestación y eventos de protesta) se siguen relevando como seguimiento interno, sin publicarse ni puntuar.",
      "Criterio de selección: fuentes públicas verificables. Privatizaciones usa un registro curado a mano y cita la norma del Boletín Oficial detrás de cada estado; su ficha declara esa carga manual. El cálculo del índice a partir de los valores publicados sí es automático.",
    ],
    tratamiento: [
      "Indicadores faltantes: los pesos se renormalizan entre los presentes, primero dentro de la dimensión y luego entre dimensiones si una queda vacía.",
      "Juicio experto: la paramétrica admite ajustes manuales por indicador con justificación escrita y fecha de vencimiento (un ajuste vencido se ignora solo); todo ajuste activo se publica junto al índice.",
      "Varios indicadores llevan calibraciones declaradas (por ejemplo, los cortes en artículos modificados o eliminados de la desregulación: 2.500 / 7.000 / 15.000 / 30.000): cada ficha las documenta.",
    ],
    normalizacion: [
      "Cada indicador, en su unidad original, se convierte a un puntaje 0–100 mediante sus umbrales —del documento institucional cuando los hay, propios y declarados en la ficha cuando no— leídos como anclas de interpolación: cada banda finita ancla su puntaje en su punto medio, las abiertas en su borde; entre anclas el puntaje es lineal, en los extremos queda plano.",
      "Hasta julio de 2026 el puntaje era escalonado por banda; la interpolación eliminó los saltos entre valores casi iguales sin tocar los umbrales.",
    ],
    agregacion: {
      latex: String.raw`\text{índice de gestión}=\sum_{\text{5 dimensiones}}\text{peso}_{\text{dim}}\times\Big(\sum_{\text{indicadores}}\text{peso}_{\text{interno}}\times\text{puntaje}_{0\text{–}100}\Big)`,
      leyenda: "Promedio ponderado en dos niveles: dentro de cada dimensión y entre dimensiones (35% reformas económicas · 25% reforma del Estado · 15% laboral · 15% privatizaciones e inversión · 10% social y orden).",
      parrafos: [
        "La agregación es compensatoria: por eso el índice incluye el flag de dimensión crítica — si una dimensión cae por debajo de su umbral, se declara junto al valor publicado en lugar de dejar que el promedio la esconda.",
        "Cada dimensión publica además su SERIE MENSUAL, y sale del mismo cálculo que el índice: es el promedio ponderado de sus indicadores, renormalizado por el peso que tiene dato ese mes, aplicado a la reconstrucción histórica. No es una cuenta aparte — es el paso intermedio del índice hecho visible. Sirve para distinguir dos situaciones que el valor agregado confunde: un índice quieto porque nada se mueve, y un índice quieto porque dos dimensiones se mueven en direcciones opuestas y se compensan.",
        "Esa serie hereda la procedencia de la reconstrucción, y conviene leerla con eso puesto: se calcula sin los ajustes del analista y llega hasta el último mes que supera el piso de cobertura y tiene datos en todas las dimensiones, que puede ser anterior al mes de la tarjeta. Un mes en el que ningún indicador de la dimensión tiene dato no deja punto: el hueco se publica como hueco, sin arrastre ni interpolación, y el panel declara desde qué mes arranca cada una.",
      ],
    },
    robustez: [
      "Análisis de sensibilidad Monte Carlo: el índice se recalcula en 1.000 escenarios perturbando los pesos ±20% y los insumos ±5% del rango entre anclas, re-puntuados por la escala interpolada. La banda del 90% de los escenarios se publica en cada edición.",
      "Se acompaña con el ejercicio de quitar cada componente por vez, para identificar cuál domina la lectura del mes.",
    ],
    validacion: [
      "Este índice no tiene validación externa, y no por falta de búsqueda: por definición. Mide lo que el gobierno HIZO —cuánto avanzó la agenda de reformas que se propuso—. Una estadística de afuera puede medir dos cosas. O mide lo que el gobierno hace, y entonces es un instrumento de la misma agenda: compararse con ella es compararse consigo mismo. O mide lo que pasa como consecuencia —el valor de las empresas, la entrada de capital, la confianza—, y entonces mezcla la ejecución con todo lo demás que mueve a la economía y a la política: el precio internacional, el ciclo electoral, las expectativas. No hay una tercera clase de estadística.",
      "Hasta septiembre de 2026 esta sección comparaba el índice contra el factor común de cuatro estadísticas del capital privado —el Merval en dólares y tres medidas de cuánto capital de afuera entra— y declaraba la validez externa como un problema abierto. Esa comparación se retiró: una casilla de validación con un número adentro se lee como aprobada, y ese número no podía confirmar un índice de ejecución. Las cuatro estadísticas siguen en el panel como contraste ajeno de los otros índices.",
      "La solidez del índice se sostiene en los otros dos controles que se publican en cada edición: cuánta información distinta aporta cada componente (redundancia) y cuánto se mueve el resultado si cambian los pesos (sensibilidad). Por el mismo motivo el índice de gestión no figura en la matriz de validación cruzada.",
    ],
    comunicacion: [
      "El color del cinturón sale del índice de gestión: verde con 75 o más, amarillo de 50 a menos de 75, naranja de 25 a menos de 50 y rojo por debajo de 25. Lo que tienen en común los cuatro cinturones son los cortes de tensión (2,5, 5 y 7,5 sobre 10: cuatro tramos iguales); el índice de impacto social está en base 100 y expresa esos mismos niveles con sus propios cortes (112,5, 100 y 87,5). La web lo muestra con el color y su palabra, sin número de tensión.",
      "Cada indicador publica su ficha, su fórmula, su tensión equivalente y los ajustes de analista activos, si los hay.",
    ],
    interpretacion: [
      { rango: "0 – 25", lectura: "Severamente apretado" },
      { rango: "25,1 – 50", lectura: "Apretado" },
      { rango: "50,1 – 75", lectura: "Moderadamente apretado" },
      { rango: "75,1 – 87,5", lectura: "Moderadamente aflojado" },
      { rango: "87,6 – 100", lectura: "Aflojado" },
    ],
    limitaciones: [
      "Mide ejecución de la agenda declarada, no la calidad ni el resultado de las reformas: un índice alto significa «se está haciendo lo prometido», no «lo prometido funciona».",
      "Varios indicadores usan calibraciones propias declaradas (planes completos, umbrales de avance) donde no existe una vara oficial.",
      "El análisis multivariado previo del estándar de la Organización para la Cooperación y el Desarrollo Económicos y el Centro Común de Investigación de la Comisión Europea (contrastar la estructura teórica con la correlación real entre indicadores) está pendiente, y no hay validación externa que lo supla: un índice de ejecución no tiene contraste externo posible.",
      "La historia es corta (los meses del mandato): la redundancia entre componentes y la sensibilidad a los pesos se leen como consistencia, no como prueba.",
    ],
    cambios: [
      { fecha: "2026-05", cambio: "Versión inicial del cinturón: doce indicadores de cumplimiento de reformas con promedio simple de avances." },
      { fecha: "2026-07-02", cambio: "Nace el índice de gestión: la paramétrica institucional de cinco dimensiones reemplaza el promedio simple. Se automatizan en la misma tanda las concesiones, la desintermediación social y la opción en salud." },
      { fecha: "2026-07-03", cambio: "Revisión metodológica: puntaje interpolado entre anclas, flag de dimensión crítica, la brecha cambiaria deja de contar dos veces (sale del compuesto de apertura), y entran al índice los juicios por riesgos del trabajo, entonces leídos como resultado de la reforma laboral (desde septiembre la ficha aclara que pertenecen a otro universo de reclamos y no miden el efecto de la reforma). El protocolo de orden público se automatiza con anclajes públicos." },
      { fecha: "2026-07-04", cambio: "Matriz de validación cruzada como tercer pilar de robustez, con el Merval en dólares como ancla propia del índice." },
      { fecha: "2026-07-20", cambio: "Planes sin intermediarios sale del índice por estar en 100; el 9 de agosto vuelve, porque un índice de avance no puede descartar las promesas cumplidas.", adr: "0189" },
      { fecha: "2026-07-25", cambio: "Reforma laboral pasa a repartirse en partes iguales entre el Fondo de Asistencia Laboral y los juicios (antes 70 y 30).", adr: "0128" },
      { fecha: "2026-07-26", cambio: "La desregulación pasa a contarse en artículos modificados o eliminados, no en normas: un decreto que reescribe quinientos artículos y una resolución que toca uno dejan de pesar igual.", adr: "0143" },
      { fecha: "2026-08-09", cambio: "La masa salarial pública sale del cálculo por dudas sobre cómo exponerla; los otros indicadores de reforma del Estado conservan su proporción.", adr: "0186" },
      { fecha: "2026-08-21", cambio: "El Fondo de Asistencia Laboral pasa a puntuar lo que rige y no lo que se dictó: deja de estar en 100 y el índice baja 3,4 puntos.", adr: "0228" },
      { fecha: "2026-08-25", cambio: "La reestructuración de organismos sale del índice: dividía normas por una meta documental, dos unidades distintas. Se sigue relevando como inventario.", adr: "0247" },
      { fecha: "2026-08-21", cambio: "El Merval en dólares deja de encabezar la validación externa —publicaba +0,75 en niveles y +0,07 al descontar la tendencia— y el cinturón pasa a publicar el panel y su factor común. La validez externa queda declarada como problema abierto, con las cuatro condiciones que tendría que cumplir una candidata fijadas de antemano. Se evaluó y se descartó el gasto en subsidios económicos, como contraste y como componente. No cambia ningún indicador, ningún peso ni ninguna banda." },
      { fecha: "2026-08-21", cambio: "Cada dimensión pasa a publicar su serie mensual, con la misma agregación del índice y los mismos meses. No cambia ningún indicador, peso ni banda: expone la capa del medio, que hasta ahora sólo existía como el valor del mes.", adr: "0231" },
      { fecha: "2026-10-24", cambio: "Planes sin intermediarios pasa a medir el hito del cese de las unidades de gestión del Potenciar Trabajo (abril de 2024): 0 antes, 100 desde entonces.", adr: "0362" },
      { fecha: "2026-10-26", cambio: "La dotación del Estado se mide contra la meta de recortar otro 10 % de la planta en 2026 y deja de estar en 100.", adr: "0364" },
      { fecha: "2026-10-26", cambio: "Entran los juicios de la Justicia Nacional del Trabajo a la reforma laboral, a pedido de la auditoría de CiGob.", adr: "0365" },
      { fecha: "2026-10-26", cambio: "El Fondo de Asistencia Laboral pasa a medirse por cinco hitos de construcción más la adopción: el puntaje sube de 55 a 100.", adr: "0370" },
      { fecha: "2026-10-26", cambio: "La libre elección de cobertura de salud pasa a medirse por hitos de implementación y no por el porcentaje de derivación directa: el puntaje sube de 55,2 a 100.", adr: "0371" },
      { fecha: "2026-10-27", cambio: "En la reforma laboral, la siniestralidad registrada en el sistema de riesgos del trabajo reemplaza a los juicios de ese sistema, con el mismo cuarto del peso: la dimensión sigue en 50 % Fondo de Asistencia Laboral, 25 % siniestralidad y 25 % juicios de la Justicia del Trabajo.", adr: "0385" },
      { fecha: "2026-09-22", cambio: "Sale la validación externa. El índice mide lo que el gobierno hace, así que no tiene contraste externo por definición; la sección deja de comparar contra el factor común del capital privado y el índice sale de la matriz de validación cruzada.", adr: "0336" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, el color del índice corta en 75, 50 y 25 (antes 60, 40 y 20), y las palabras de la tabla de lectura se alinean con esos cortes: 25, 50, 75 y 87,5 (antes 20, 40, 60 y 80). Esta ficha seguía mostrando los cortes viejos.", adr: "0427" },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // ITCIS — índice base-100 del cinturón de impacto social (checklist OCDE/JRC)
  // ═══════════════════════════════════════════════════════════════════════
  itvc: {
    tipo: "indice",
    id: "itvc",
    sigla: "ITCIS",
    nombreLargo: "Índice de Tensión del Cinturón de Impacto Social",
    base100: true,
    cinturon: "vida_cotidiana",
    resumen: "Índice de seguimiento: los componentes se comparan contra el arranque del mandato y la canasta de servicios contra umbrales internacionales de asequibilidad por rubro. Más de 100 = mejores condiciones; menos de 100 = peores.",
    marcoConceptual: [
      "El cinturón de impacto social mide el bolsillo y la calle: ingresos contra canasta, precios sensibles, la mora y la carga de deuda de las familias, el empleo y sus prospectivas, y el clima de confianza y seguridad.",
      "El marco proviene del documento institucional del índice en versión base 100 (Fundación CIGOB, julio de 2026), heredero del Monitor de la Vida Cotidiana de mayo de 2026. Los componentes miden evolución acumulada contra el arranque del mandato; la canasta de servicios es la excepción documentada y usa anclas internacionales de asequibilidad.",
    ],
    seleccion: [
      "Todos puntúan: el cinturón no tiene indicadores de contexto — lo que no integra el índice no se publica como tarjeta.",
      "Criterio: fuentes públicas con serie reconstruible al 4º trimestre de 2023 — o con línea de base declarada. Servicios públicos usa umbrales internacionales separados para agua+energía y transporte porque comparar contra las tarifas subsidiadas de 2023 falseaba su asequibilidad.",
    ],
    tratamiento: [
      "Componentes faltantes: los pesos se renormalizan dentro de la dimensión y entre dimensiones; ante una fuente caída, el indicador mantiene su último valor publicado marcado como desactualizado.",
      "Polaridad: los componentes donde «más es peor» —informalidad, mora y carga del servicio de deuda, subocupacion_demandante, peso del trabajo independiente, victimización y búsquedas de urgencia— se invierten para que en todos valga la misma lectura: por encima de 100, mejora.",
      "Recorte asimétrico declarado: todos los componentes salvo motorización total se acotan a un techo de 140 (un boom puntual no compra compensación ilimitada) y deliberadamente NO tienen piso — el deterioro no se recorta, se señaliza con el flag de dimensión crítica. Motorización total está exenta porque su peso efectivo limita el aporte y 140 no es un extremo frente a su historia; la ficha del componente cuantifica ambos argumentos.",
    ],
    normalizacion: [
      "Cada componente es un índice continuo. Dieciocho se rebasean a 100 = promedio del 4º trimestre de 2023 (o su base declarada); servicios públicos transforma la mayor tensión entre agua+energía y transporte, con 100 = tensión 5. Las transformaciones están documentadas en cada ficha.",
    ],
    agregacion: {
      latex: String.raw`\begin{gathered}\text{índice de impacto social}=\sum_d w_d\sum_{i\in d}w_i\,\operatorname{cap}_i(x_i)\\[3pt]\operatorname{cap}_i(x)=\begin{cases}x,&i=\text{motorización total}\\\min(x,140),&\text{resto}\end{cases}\end{gathered}`,
      leyenda: "Promedio ponderado en dos niveles (20,16% ingresos · 7,9% consumo · 25% presión de precios · 24,19% empleo · 10% vulnerabilidad financiera · 8,25% confianza y percepción · 4,5% seguridad), con el techo de recorte declarado.",
      parrafos: [
        "La agregación es compensatoria y el flag de dimensión crítica lo declara cuando una dimensión cae por debajo del umbral. Cuáles están marcadas se lee en la tabla de composición, que se recalcula con cada actualización: nombrarlas acá dejaría el texto viejo al mes siguiente.",
        "El índice y la tensión son DOS ESCALAS DISTINTAS y conviene no confundirlas. El índice suma niveles: cada componente vale lo que vale contra su base de 2023, y esos números se promedian. La tensión es una lectura del resultado —5 − (índice − 100) × 0,2, recortada al rango 0-10— pensada para ponerlo en la misma vara que los otros cinturones. La tensión que aparece en la ficha de cada componente aplica esa misma fórmula a ese componente solo, y sirve para leerlo, no para calcular: al índice entra el nivel, nunca la tensión.",
        "Eso explica algo que sorprende: varios componentes aparecen a la vez en el extremo verde o en el rojo. No es que midan lo mismo — es que el color se satura en los extremos, y el componente seguiría mejorando o empeorando más allá. El índice de cada componente, que no se recorta, muestra la diferencia.",
        "Hay además un segundo recorte, éste sí sobre el número que entra al índice: salvo motorización total, ningún componente puede superar 140 (un salto puntual de uno solo no compra compensación ilimitada en el promedio). El recorte es sólo hacia arriba: las caídas no se recortan, se señalizan con el flag de dimensión crítica. La tabla de composición identifica cada componente recortado, su nivel crudo y cuánto resta el recorte; también marca la excepción cuando supera 140.",
        "Cada dimensión publica además su SERIE MENSUAL, y sale del mismo cálculo que el índice: es el promedio ponderado de sus indicadores, renormalizado por el peso que tiene dato ese mes, aplicado a la reconstrucción histórica. No es una cuenta aparte — es el paso intermedio del índice hecho visible. Sirve para distinguir dos situaciones que el valor agregado confunde: un índice quieto porque nada se mueve, y un índice quieto porque dos dimensiones se mueven en direcciones opuestas y se compensan.",
        "Esa serie hereda la procedencia de la reconstrucción, y conviene leerla con eso puesto: se calcula sin los ajustes del analista y llega hasta el último mes que supera el piso de cobertura y tiene datos en todas las dimensiones, que puede ser anterior al mes de la tarjeta. Un mes en el que ningún indicador de la dimensión tiene dato no deja punto: el hueco se publica como hueco, sin arrastre ni interpolación, y el panel declara desde qué mes arranca cada una.",
        "Dos cosas de esa serie en este cinturón. Las dimensiones con pocos componentes tienen una serie muy pegada a la de ellos —vulnerabilidad financiera son dos, y la mora se lleva el 70%—, así que ahí la serie no agrega información sobre el componente: lo que agrega es ponerlo en la misma escala que las otras seis dimensiones, que es lo único que permite comparar cuánto se movió cada una. Y el techo de recorte se aplica al COMPONENTE antes de promediar, nunca a la dimensión, así que la serie de la dimensión agrega componentes ya recortados: es el mismo número que entra al índice.",
      ],
    },
    robustez: [
      "Análisis de sensibilidad Monte Carlo: el índice se recalcula en 1.000 escenarios perturbando los pesos ±20% (al ser componentes continuos, el ruido de insumos llega vía el propio rebase). La banda del 90% de los escenarios se publica en cada edición.",
      "Se acompaña con el ejercicio de quitar cada componente por vez.",
    ],
    validacion: [
      "El índice se reconstruye mes a mes desde diciembre de 2023 y se contrasta contra un PANEL de estadísticas externas, no contra una sola. No es una preferencia de método: no hay una serie única en condiciones de hacer de referencia, y el motivo forma parte del resultado.",
      "El ancla era el consumo medido —las ventas en supermercados a precios constantes del Instituto Nacional de Estadística y Censos (INDEC)— y dejó de serlo porque pasó a ser COMPONENTE del índice. Mide condiciones materiales del hogar, así que le corresponde integrar el índice de impacto social y no juzgarlo: es la misma regla que antes había desplazado a la confianza del consumidor, que también componía el índice.",
      "El reemplazo conceptualmente correcto está identificado y declarado: el consumo privado que el INDEC publica en las Cuentas Nacionales a precios constantes. No es un canal del consumo del hogar sino su agregado, que es exactamente lo que el cinturón dice medir. Todavía no puede usarse: es trimestral y arranca junto con la base del índice, así que la muestra son nueve trimestres y la correlación en primeras diferencias se mueve entre 0,17 y 0,73 según qué trimestre se quite. Un número que depende de cuál dato se saque no es un número publicable.",
      "El umbral de promoción queda fijado por adelantado, antes de volver a mirar la correlación: pasa a ser la serie de referencia del cinturón cuando acumule 20 trimestres, hacia fines de 2028. Fijarlo ahora es lo que impide que la decisión termine dependiendo del número que dé ese día.",
      "Su solapamiento con el índice también queda declarado y medido, porque el consumo privado contiene a las ventas en supermercados, que ahora son componente: la encuesta de supermercados representa el 4,49% del consumo privado en promedio del período (5,68% al inicio, 3,68% en el último trimestre disponible). El acoplamiento existe, es de segundo orden y se publica en vez de omitirse.",
      "Mientras tanto el contraste es el panel completo, y el gráfico compara el índice contra el FACTOR COMÚN de las estadísticas de su terreno que miden volúmenes físicos consumidos por el hogar —electricidad, gas, transporte, combustible—: lo que todas ellas comparten, en lugar de cualquiera de ellas suelta. Las cargas de cada una y la varianza que el factor explica se publican acá abajo.",
      "Del panel se reportan dos promedios —contra las estadísticas del propio terreno y contra las ajenas— y la brecha entre ambos, en niveles y en primeras diferencias. La segunda es la que manda: en una muestra de unos treinta meses casi todas las series argentinas comparten la tendencia del período, así que un valor alto en niveles puede ser sólo eso.",
      "La confianza del consumidor se sigue publicando como contraste que DISTINGUE en vez de confirmar: sirve para mostrar que la percepción y las condiciones materiales no son lo mismo. Que ese número sea más bajo no es una falla del índice, es el resultado.",
      "La matriz de validación cruzada compara además cada índice del informe contra todos los contrastes a la vez, para ver si correlaciona más con el propio que con los ajenos. No se cumple en todos los casos y la matriz lo declara.",
    ],
    comunicacion: [
      "El color del cinturón sale del índice de impacto social: verde con 112,5 o más, amarillo de 100 a menos de 112,5, naranja de 87,5 a menos de 100 y rojo por debajo de 87,5. Un índice en 100 —sin cambios contra el arranque— queda justo en el borde: con 100 es amarillo y apenas por debajo ya es naranja. La lectura en palabras de la tabla de abajo sale del mismo color, así que nunca dicen cosas distintas. Son los mismos cortes que en los otros tres cinturones, llevados a la escala base 100, y la web los muestra con el color y su palabra, sin número de tensión.",
      "Cada componente publica su ficha con la transformación exacta, su nivel actual y su peso.",
    ],
    interpretacion: [
      { rango: "112,5 o más", lectura: "Mejora sustancial frente al inicio del mandato" },
      { rango: "100 – 112,5", lectura: "Igual o algo mejor que al inicio del mandato" },
      { rango: "87,5 – 100", lectura: "Peor que al inicio del mandato" },
      { rango: "< 87,5", lectura: "Deterioro sustancial frente al inicio del mandato" },
    ],
    limitaciones: [
      "Mide evolución contra un punto de partida, no niveles absolutos: un país que arranca mal y mejora poco puntúa mejor que uno que arranca bien y empeora poco.",
      "El punto de partida (4º trimestre de 2023) contiene la devaluación de diciembre: parte de las mejoras medidas es rebote del pozo — auditado y declarado, con la base mantenida por diseño del documento institucional.",
      "Dos discusiones de diseño están abiertas y declaradas: el peso de la brecha salarial en el índice y el signo con el que puntúa el trabajo independiente, que admite leerse como precarización o como emprendedorismo.",
      "El análisis multivariado previo del estándar de la Organización para la Cooperación y el Desarrollo Económicos y el Centro Común de Investigación de la Comisión Europea está pendiente; la eliminación del doble conteo salario/comida (detectado por correlación casi perfecta entre dos componentes) fue un paso en esa dirección.",
    ],
    cambios: [
      { fecha: "2026-10-26", cambio: "La dimensión «Ingresos y consumo» se parte en dos, a pedido de Luis: «Ingresos» (salario contra canasta y pobreza, 20,16% del índice) y «Consumo» (supermercados, motorización, motos por auto y carnes, 7,9%). Cada componente conserva su peso en el índice, así que el índice no se mueve (93,6); con los datos del 26 de octubre de 2026 la dimensión que era 109,0 se lee como Ingresos 114,6 y Consumo 94,6.", adr: "0373" },
      { fecha: "2026-05", cambio: "Versión inicial del cinturón: fórmulas de tensión ancladas por indicador, promediadas." },
      { fecha: "2026-07-03", cambio: "Nace el índice de impacto social base 100: reemplaza el promedio de fórmulas ancladas por la evolución acumulada contra el 4º trimestre de 2023, con robustez Monte Carlo y flag de dimensión crítica publicados. Los patentamientos pasan al acumulado móvil de 12 meses por estacionalidad." },
      { fecha: "2026-07-04", cambio: "Barrido componente por componente: la victimización pasa de la serie anual de denuncias a la encuesta mensual; se elimina el doble conteo salario/comida (dos componentes correlacionaban 0,985); se aplica el techo de recorte 140 sin piso; el sentimiento digital pasa a puntuar tras un banco de pruebas empírico; y la matriz de validación cruzada queda como tercer pilar de robustez." },
      { fecha: "2026-07-15", cambio: "La mora de las familias se separa como indicador propio de la dimensión de vulnerabilidad financiera (antes iba multiplicada dentro del endeudamiento): la deuda mide el acceso al crédito y la mora, si esa deuda se puede pagar. El índice pasa a catorce indicadores puntuables y la dimensión reparte 50/50." },
      { fecha: "2026-08-19", cambio: "El cinturón pasa a llamarse Impacto Social y el índice, índice de impacto social. Cambia la etiqueta, no la composición: ninguna clave de datos, ninguna serie y ningún peso se tocan.", adr: "0212" },
      { fecha: "2026-08-20", cambio: "La informalidad se muda de la dimensión de ingresos y consumo a la de prospectivas de empleo (hoy Empleo), que es donde mide. Los pesos de las dos dimensiones se ajustan para que el peso efectivo de cada componente quede intacto: se mueve de casa, no de importancia. Ingresos pasa de 37% a 28,06% y empleo de 15% a 24,19%.", adr: "0214" },
      { fecha: "2026-08-20", cambio: "El componente de proteína animal pasa a puntuar el consumo TOTAL de carnes y no la carne vacuna sola: buena parte de la caída de la vacuna es sustitución hacia pollo y cerdo, y leerla como pérdida de poder adquisitivo era un falso positivo. La vacuna sigue relevándose como diagnóstico, sin tarjeta propia.", adr: "0217" },
      { fecha: "2026-08-21", cambio: "Dos cambios en la dimensión de empleo. El cierre de pequeñas y medianas empresas pasa a medirse con los empleadores activos de la Superintendencia de Riesgos del Trabajo (SRT) en lugar del índice de producción industrial (IPI) manufacturero, que era una aproximación por producción industrial. Y entra el peso del trabajo independiente como su contracara. El índice queda con diecisiete componentes y cuatro de los seis de la dimensión miden empleo directamente.", adr: "0218,0219" },
      { fecha: "2026-08-21", cambio: "Entra el patentamiento de autos a la dimensión de ingresos y consumo, con el mismo peso y la misma transformación que el de motos. El índice queda con dieciocho componentes. La razón no es sumar un dato más de consumo: con motos solas, un aumento del patentamiento se lee siempre como mejora, y la moto es además el sustituto barato del auto. Las dos series juntas distinguen más consumo de bajar de categoría.", adr: "0223" },
      { fecha: "2026-08-21", cambio: "Las ventas en supermercados a precios constantes dejan de ser el ancla de validación externa y entran como componente de la dimensión de ingresos y consumo, con 20% interno. El índice queda con dieciocho componentes y es la primera vez que uno mide volumen efectivamente comprado. En el mismo movimiento el cinturón deja de tener ancla única y su contraste pasa a ser el panel: el reemplazo natural —el consumo privado de las Cuentas Nacionales— existe pero todavía tiene nueve trimestres, y queda declarado como referencia en formación con su umbral de promoción fijado de antemano.", adr: "0225" },
      { fecha: "2026-08-21", cambio: "La carga del servicio de deuda de las familias entra como segunda pata de vulnerabilidad financiera, con 30% interno; la mora conserva 70%. El índice queda con diecinueve componentes." },
      { fecha: "2026-08-21", cambio: "Cada dimensión pasa a publicar su serie mensual, con la misma agregación del índice y los mismos meses. No cambia ningún indicador, peso ni banda: expone la capa del medio, que hasta ahora sólo existía como el valor del mes.", adr: "0233" },
      { fecha: "2026-10-07", cambio: "Entra la confianza en el Gobierno de la Universidad Torcuato Di Tella a la dimensión de confianza y percepción, que estaba vacía desde que se suspendió el sentimiento digital en agosto. Recupera su 8,25% y el índice queda con dieciocho componentes rebaseados a 2023. Con los datos de septiembre el índice pasa de 92,5 a cerca de 93,6. La misma serie deja de usarse para validar el índice político.", adr: "0345" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, el color del índice corta en 112,5, 100 y 87,5 (antes 105, 95 y 85): un índice en 100 pasa a estar en el borde entre amarillo y naranja. Las palabras de la tabla de lectura no cambian. Esta ficha seguía mostrando los cortes viejos.", adr: "0427" },
    ],
  },

  // ═══════════════════════════════════════════════════════════════════════
  // ITCP — índice compuesto del cinturón político (checklist OCDE/JRC)
  // ═══════════════════════════════════════════════════════════════════════
  itcp: {
    tipo: "indice",
    id: "itcp",
    sigla: "ITCP",
    nombreLargo: "Índice de Tensión del Cinturón Político",
    cinturon: "politica",
    resumen: "Mide el capital político del gobierno —la capacidad de gobernar con otros actores, no la popularidad— en una escala 0–100: 0 = mínimo capital político, 100 = máximo. Los pesos son editoriales y explícitos.",
    marcoConceptual: [
      "El cinturón político mide el capital político del gobierno según el marco de Carlos Matus (Política, Planificación y Gobierno): la capacidad de gobernar con otros actores —el Congreso, las provincias, el propio bloque legislativo, la calle y el sector empresarial—, no la popularidad medida en encuestas. Se organiza en cinco dimensiones: poder legislativo, alianzas territoriales, cohesión interna del oficialismo, conflicto social y sector empresarial. La cobertura de cargos de juez se lee dentro de poder legislativo, porque depende del acuerdo del Senado.",
      "A diferencia del índice macroeconómico, el índice de gestión y el índice de impacto social, no existe un documento institucional previo que fije estos pesos. Son una decisión editorial explícita: poder legislativo 38,71%, alianzas territoriales 20,43%, cohesión interna 16,13%, conflicto social 10,75% y sector empresarial 13,98%. Desde octubre de 2026 el índice no incluye intención de voto: el proyecto distingue capital político de popularidad.",
    ],
    seleccion: [
      "El tablero publica solo lo que integra el índice: cuatro indicadores retirados conservan ficha histórica y otros seguimientos no puntuables permanecen internos, sin tarjeta pública. El esquema reemplazó a un promedio simple que pesaba todo por igual, sin distinguir actores ni mecanismos de poder.",
      "Criterio de selección: fuentes públicas verificables y automatizables. El alineamiento de los gobernadores —una estimación manual sin fuente pública estructurada— se retiró del índice en julio de 2026 y lo reemplazó el alineamiento de voto de los senadores por provincia, una conducta observable.",
      "La revisión editorial de julio de 2026 acotó el objeto a la capacidad de gestionar y avanzar la agenda, pero amplió los actores observados: además del Parlamento, las alianzas territoriales, la cohesión y la conflictividad, incorporó la respuesta del Poder Judicial y del sector privado. La rotación del gabinete y el volumen de protestas de la Ciudad de Buenos Aires quedaron fuera del puntaje.",
    ],
    tratamiento: [
      "Indicadores faltantes: los pesos se renormalizan entre los presentes, primero dentro de la dimensión y, si una dimensión queda vacía, entre dimensiones.",
      "Juicio experto: la paramétrica admite ajustes manuales por indicador con justificación escrita y fecha de vencimiento (un ajuste vencido se ignora solo); todo ajuste activo se publica junto al índice.",
      "Varios indicadores del cinturón son incorporaciones o redefiniciones de julio de 2026: sus series mensuales se reconstruyeron hacia atrás desde las fuentes y sus umbrales se calibraron contra esa historia. La excepción es la adhesión provincial, cuyos umbrales no se recalibraron porque la adhesión es un proceso acumulativo todavía en curso.",
    ],
    normalizacion: [
      "Cada indicador, en su unidad original, se convierte a un puntaje 0–100 mediante umbrales por banda, leídos como anclas de interpolación: cada banda finita ancla su puntaje en su punto medio, las abiertas en su borde; entre anclas el puntaje es lineal, en los extremos queda plano.",
      "A diferencia de índice macroeconómico/índice de gestión, cuyos umbrales provienen de un documento institucional, acá los umbrales de los indicadores originales heredan el criterio de la fórmula que reemplazan, y los de los indicadores incorporados en julio de 2026 se calibraron contra la serie mensual reconstruida de cada uno (la ficha de cada indicador documenta sus cortes y su calibración).",
    ],
    agregacion: {
      latex: String.raw`\text{índice político}=\sum_{\text{5 dimensiones}}\text{peso}_{\text{dim}}\times\Big(\sum_{\text{indicadores}}\text{peso}_{\text{interno}}\times\text{puntaje}_{0\text{–}100}\Big)`,
      leyenda: "Promedio ponderado en dos niveles: 38,71% poder legislativo · 20,43% alianzas territoriales · 16,13% cohesión interna · 10,75% conflicto social · 13,98% sector empresarial.",
      parrafos: [
        "La agregación es compensatoria: una dimensión alta puede tapar una baja. Por eso el índice incluye el flag de dimensión crítica: si una dimensión cae por debajo de su umbral, se declara junto al valor publicado en lugar de dejar que el promedio la esconda.",
        "Cada dimensión publica además su SERIE MENSUAL, y sale del mismo cálculo que el índice: es el promedio ponderado de sus indicadores, renormalizado por el peso que tiene dato ese mes, aplicado a la reconstrucción histórica. No es una cuenta aparte — es el paso intermedio del índice hecho visible. Sirve para distinguir dos situaciones que el valor agregado confunde: un índice quieto porque nada se mueve, y un índice quieto porque dos dimensiones se mueven en direcciones opuestas y se compensan.",
        "Esa serie hereda la procedencia de la reconstrucción, y conviene leerla con eso puesto: se calcula sin los ajustes del analista y llega hasta el último mes que supera el piso de cobertura y tiene datos en todas las dimensiones, que puede ser anterior al mes de la tarjeta. Un mes en el que ningún indicador de la dimensión tiene dato no deja punto: el hueco se publica como hueco, sin arrastre ni interpolación, y el panel declara desde qué mes arranca cada una.",
      ],
    },
    robustez: [
      "Análisis de sensibilidad Monte Carlo: el índice se recalcula en 1.000 escenarios perturbando los pesos ±20% y los insumos ±5% del rango entre anclas, re-puntuados por la escala interpolada. La banda donde cae el 90% de los escenarios se publica junto al valor en cada edición.",
      "Se acompaña con el ejercicio de quitar cada componente por vez, para identificar cuál domina la lectura del mes.",
    ],
    validacion: [
      "El índice político se contrasta contra el índice de incertidumbre de política económica de Argentina (Economic Policy Uncertainty, EPU: minería de texto sobre diarios locales, la misma familia metodológica que el índice de Baker/Bloom/Davis): el índice reconstruido mes a mes se correlaciona contra el EPU, con correlación esperada negativa (más capital político, menos incertidumbre de política en la prensa). El resultado se publica en la sección de validación del cinturón.",
      "Participa además de la matriz de validación cruzada que compara a la vez los tres índices del informe que tienen contraste externo —índice macroeconómico, índice de impacto social e índice político— contra sus tres anclas, publicada en la página del cinturón. El índice de gestión no participa: un índice de ejecución no tiene contraste externo.",
    ],
    comunicacion: [
      "El color del cinturón sale del índice político: verde con 75 o más, amarillo de 50 a menos de 75, naranja de 25 a menos de 50 y rojo por debajo de 25. Lo que tienen en común los cuatro cinturones son los cortes de tensión (2,5, 5 y 7,5 sobre 10: cuatro tramos iguales); el índice de impacto social está en base 100 y expresa esos mismos niveles con sus propios cortes (112,5, 100 y 87,5). La web lo muestra con el color y su palabra, sin número de tensión.",
      "Cada indicador del cinturón publica su ficha, su fórmula y su tensión equivalente, junto con los ajustes de analista activos, si los hay.",
    ],
    interpretacion: [
      { rango: "0 – 25", lectura: "Severamente apretado" },
      { rango: "25,1 – 50", lectura: "Apretado" },
      { rango: "50,1 – 75", lectura: "Moderadamente apretado" },
      { rango: "75,1 – 87,5", lectura: "Moderadamente aflojado" },
      { rango: "87,6 – 100", lectura: "Aflojado" },
    ],
    limitaciones: [
      "Los pesos de las cinco dimensiones no provienen de un documento institucional previo, a diferencia de los otros tres índices del informe: son una decisión editorial explícita, declarada como tal.",
      "Varios de los indicadores son incorporaciones de julio de 2026: sus umbrales se calibraron contra series mensuales reconstruidas de unos dos años — una historia real pero corta, que cubre un solo gobierno.",
      "Su validación externa es la más reciente del sistema: varios componentes tienen historia corta y la reconstrucción de los meses más antiguos se apoya en los indicadores de serie más larga (con un piso de cobertura declarado) — las correlaciones se leen como consistencia, no como prueba.",
      "El alineamiento territorial se mide por el comportamiento de voto de los senadores, no por la postura del Poder Ejecutivo provincial: no existe todavía una fuente pública estructurada que mida directamente el alineamiento de los gobernadores.",
      "El análisis multivariado previo del estándar de la Organización para la Cooperación y el Desarrollo Económicos y el Centro Común de Investigación de la Comisión Europea (contrastar la estructura teórica con la correlación real entre los indicadores) está pendiente, igual que en el resto de los índices del informe.",
    ],
    cambios: [
      { fecha: "2026-07-07", cambio: "Nace el índice político: reemplaza al promedio simple de nueve indicadores por la paramétrica de cinco dimensiones ponderadas, con flag de dimensión crítica y ajustes de analista con vencimiento. Se incorporan tres indicadores —cohesión de bloque en el Senado, adhesión provincial a un régimen de inversión y variación de protestas en la Ciudad de Buenos Aires— y se redefine la cohesión de bloque en Diputados, de una estimación manual a un cálculo automático sobre las votaciones nominales." },
      { fecha: "2026-07-08", cambio: "El alineamiento de gobernadores (estimación manual, congelada por falta de fuente) se retira del índice; lo reemplaza el alineamiento de voto de los senadores por provincia, calculado en forma automática de las votaciones nominales del Senado." },
      { fecha: "2026-07-09", cambio: "Recalibración contra historia real: los umbrales de la cohesión de bloque (ambas cámaras), el alineamiento de senadores y las protestas se recalibran con series mensuales reconstruidas desde las fuentes (24 a 31 meses). Se publica la validación externa del índice contra el EPU de Argentina." },
      { fecha: "2026-07-09", cambio: "Se incorporan dos indicadores: las derrotas legislativas del Ejecutivo (vetos insistidos y decretos rechazados, acumulados en 12 meses) en la dimensión de poder legislativo, y la rotación del gabinete en la de cohesión interna." },
      { fecha: "2026-07-10", cambio: "Revisión editorial del cinturón: el índice se acota a la capacidad de gestionar y avanzar la agenda de gobierno. La rotación del gabinete y las protestas en la Ciudad de Buenos Aires salen del puntaje y del tablero (su recolección continúa como seguimiento interno), y la cohesión del bloque en Diputados y en el Senado se fusiona en un único indicador bicameral (Diputados 65%, Senado 35%), con umbrales recalibrados contra la serie compuesta." },
      { fecha: "2026-07-11", cambio: "En la dimensión de conflicto social, la conflictividad nacional (eventos de protesta y disturbios de todo el país, serie mensual completa) reemplaza a la medición anterior basada en informes de conflictividad, que no permitía una serie comparable." },
      { fecha: "2026-07-15", cambio: "Las comisiones sin sanción salen del puntaje: su fuente es ciega a las sanciones del Senado y se solapa con la eficacia legislativa corregida. Poder legislativo queda con cuatro indicadores." },
      { fecha: "2026-07-16", cambio: "Se incorpora el bloqueo legislativo sostenido a la dimensión de poder legislativo: la contracara de las derrotas (qué porción de las normas propias desafiadas en el recinto sigue en pie). El índice pasa a once indicadores puntuables y los pesos internos de la dimensión se redistribuyen." },
      { fecha: "2026-10-27", cambio: "En poder legislativo, las sesiones caídas por falta de quórum y las normas desafiadas en el recinto salen y entran los vetos que el Congreso dio vuelta con dos tercios en las dos cámaras y los decretos que derogó con el rechazo de las dos. Con los datos de hoy las dos ventanas dan cero, como daban las anteriores, y el índice no cambia." , adr: "0377" },
      { fecha: "2026-11-04", cambio: "La dimensión del Poder Judicial se disuelve y la cobertura de cargos de juez pasa a poder legislativo, que suma su 16,13% y queda con el 38,71% del índice. Sale la producción legislativa. Poder legislativo se reparte así: eficacia legislativa 30%, decretos de necesidad y urgencia por ley 25%, cobertura de cargos de juez 20%, vetos insistidos 12,5% y decretos derogados 12,5%. Con los datos del 4 de noviembre de 2026 el índice pasa de 67,7 a 67,6.", adr: "0422" },
      { fecha: "2026-10-27", cambio: "El Poder Judicial queda con la cobertura de cargos de juez: salen la tasa de resolución de la Corte y la actividad de las comisiones de control del Consejo, que miden a la Justicia y no al Ejecutivo. La dimensión pasa de 57,1 a 62,0 y el índice de 71,6 a 72,4.", adr: "0374" },
      { fecha: "2026-07-31", cambio: "El índice alcanza su estructura vigente de siete dimensiones y dieciocho indicadores: incorpora el Poder Judicial y el sector privado como actores diferenciados, y amplía la medición legislativa. La composición y los pesos vigentes quedan publicados en la tabla del índice." },
      { fecha: "2026-08-21", cambio: "Cada dimensión pasa a publicar su serie mensual, con la misma agregación del índice y los mismos meses. No cambia ningún indicador, peso ni banda: expone la capa del medio, que hasta ahora sólo existía como el valor del mes.", adr: "0231" },
      { fecha: "2026-10-07", cambio: "Sale la dimensión de imagen y voto, cuyo único indicador era la ventaja electoral del Votómetro: el Votómetro deja el Monitor y pasa a ser un producto aparte. Su 7% se reparte entre las seis dimensiones restantes en proporción a su peso, así que el orden entre ellas no cambia. El índice queda en seis dimensiones y sube de 71,2 a 73,8 con los datos del 7 de octubre. La validación externa deja de usar la confianza en el Gobierno de Di Tella, que pasa a integrar el índice de impacto social, y el índice político se queda sin factor común: se sigue publicando su correlación con la incertidumbre de política.", adr: "0344,0345" },
      { fecha: "2026-10-27", cambio: "La dimensión de cohesión interna suma un indicador nuevo, los votos ajenos al aprobar leyes (cuántos votos de otros bloques hicieron falta, como % de las bancas de la cámara), y se reparte a partes iguales con la cohesión del bloque. El peso de la dimensión no cambia; la cohesión pasa de 16,1% a unos 8% del índice.", adr: "0376" },
      { fecha: "2026-11-13", cambio: "Con el semáforo de cuatro tramos iguales, el color del índice corta en 75, 50 y 25 (antes 60, 40 y 20), y las palabras de la tabla de lectura se alinean con esos cortes: 25, 50, 75 y 87,5 (antes 20, 40, 60 y 80). Esta ficha seguía mostrando los cortes viejos.", adr: "0427" },
    ],
  },
};

// Las fichas que existen en la edición de `mes`: las que entran desde un mes
// posterior no tienen página ni se cuentan (ADR-0459).
export function idsDeFichas(mes: string): string[] {
  return Object.keys(FICHAS).filter(id => {
    const f = FICHAS[id];
    return !(f.tipo === "indicador" && f.desde && mes < f.desde);
  });
}
