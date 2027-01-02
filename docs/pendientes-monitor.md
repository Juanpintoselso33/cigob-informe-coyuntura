# Pendientes del Monitor

Armado el 26-oct-2026 con lo que pidió Juan y los documentos de Luis y Marcos por
WhatsApp hasta el 26-oct a las 16:54 (originales en `docs/pedidos/originales/`, texto en
`docs/pedidos/texto/`). Reordenado el 29-oct-2026: arriba lo que falta; abajo, condensado,
lo hecho. **No se arranca nada de acá sin que Juan lo pida.**

Marcas: **[J]** pedido de Juan · **[L]** documento de Luis · **[M]** documento de Marcos ·
**decidido** = Juan ya dijo que sí · **decidir** = falta su decisión · **sin verificar** = no
se pudo confirmar contra los ADR ni el código.

Fechas acordadas (reunión del Votómetro, 21-oct): Monitor general a principios de
noviembre; Votómetro a fines de noviembre.

Las decisiones de método de la auditoría del 28-oct están en el documento «Decisiones de
método del Monitor — auditoría del 28-oct» (https://claude.ai/artifact/DrXmpa1BhLJH8niWRmzeoU).

---

## 0a. Edición de diciembre (reunión del 28-dic-2026)

- **Corte: 31-dic. Publicación: miércoles 13-ene, con OK de Juan.** La etiqueta `mensual-2026-12` va en
  `6045eebb` (corrida del 1-ene a la tarde), no en la corrida del 31: ésa no tiene los patentamientos ni los
  comunicados de fin de diciembre. Los datos se cortan igual al 31-dic. Ensayado el 1-ene: entra todo. No usar
  «publicar» del workflow el 13: congela con los datos de ese día (ver la edición de noviembre).
- **La recaudación de noviembre entra (2-ene, ADR-0461), así que la etiqueta deja de ir en `6045eebb`.** Va en la
  primera corrida que traiga noviembre en recaudación, resultado primario, IVA y cheque, y comercio exterior. El
  commit se anota acá cuando la vista previa esté rehecha con él.
- **Al publicar, subir las fichas al día.** Están hechas y probadas en la rama local `fichas-diciembre` (carpeta
  `wt-fichas`): EPH, IPC, supermercados, industria, alquiler, confianza en el Gobierno, transferencias, inversión
  física, los cinco componentes de «Consumo» que ceden peso y la del índice, con sus seis ADR. El 13: rebasar sobre
  main, correr la suite y subir junto con la edición. Antes no: se verían en la edición de noviembre.
- **Comunicados de fin de diciembre codificados el 1-ene** (CAC, apoyo; SRA 266 y 268, neutros; dos lecturas
  ciegas en acuerdo). Diciembre del campo cierra en -0,011 (noviembre, -0,163). Con `6045eebb`
  el campo sale con diciembre.
- **Campo en enero: salta a -0,417 porque la Rural deja de promediar** (2 comunicados con postura en doce meses;
  el mínimo es 3). No es que el campo critique más: se va la cámara que más apoyaba. La tarjeta lo dice desde el
  1-ene, y también si la cámara contaba el mes anterior.
- **[L] Nafta y luz en «Consumo», suma cero: decidir.** El peso de la dimensión en el índice no cambia. Falta
  el documento de Luis con las ponderaciones: se buscó el 28-dic en WhatsApp, Drive, correo y Slack y no está.
  Medido con los datos de ese día (nafta 92,9; luz 99,7; índice de impacto social hoy 100,87):
  - 5 % cada una, ceden todos en proporción: 100,88.
  - 10 % cada una, ceden todos en proporción (lo que hacía ADR-0448): 100,90.
  - 5 % cada una, ceden sólo los dos de vehículos: 100,68.
  - Los siete por igual: 101,27.
  **Juan, 1-ene: entran en la edición de diciembre**, con los pesos de Luis (10 % cada una, ADR-0459). Falta
  contárselo a Luis y a Diego antes del 13.
- **[J] Fuentes que publican sólo el último dato: relevadas el 1-ene.** Por cuánto aguantan una caída:
  - **Nada (tiempo real):** alertas de transporte de la Ciudad. No se publican. El canal de colectivos no se leyó
    nunca entre el 2-jul y el 1-ene (ADR-0014, actualización); arreglado. Corre aparte, dos veces por día.
  - **Hasta fin de mes:** padrón de empleadores de ARCA (se reemplaza cada semana; se guarda un valor por mes). No
    se publica.
  - **Hasta la edición siguiente:** informe provisorio de siniestralidad de la SRT; padrón de jueces de Justicia.
    Lo ya leído queda guardado.
  - **Cerca de un año (informes con ventana móvil):** medicamentos, leche, CAC, Scentia, NielsenIQ y Palermo. No se
    publican.
  - **No era una de estas: patentamientos comerciales (DNRPA).** El código decía que la fuente sólo trae el mes
    corriente, pero publica archivos anuales desde 2018. **Juan, 1-ene: entran ya y salen en diciembre**
    (ADR-0460). Con octubre, la inversión física pasa de -1,05 a -1,85 y su puntaje, de 58,9 a 58,2.
- **Con fecha:** conciliación judicial, renovar el 11-ene (vence el tope de 14 días). Clave de la API del
  INDEC, renovar en abril (vence el 1-may-2027).
- **Di Tella:** su planilla no se puede leer; la confianza se carga a mano cada mes (ADR-0455).

## 0. Edición de noviembre (publicada el 1-dic-2026, retirada el 2-dic, republicada el 3-dic con la lectura de Luis)

- **Republicada el 3-dic con `lectura-del-mes/2026-11.md`**, el texto de Luis tal como lo mandó (pidió no
  corregirlo: «publicalo como te lo pasé ... corregiremos después»). Revisión contra la edición: seis cifras
  salieron del diario del 2-dic y no de noviembre (saldo comercial 16 vs 15,1; crédito −1,1 vs −1,7;
  dotación 23 vs 22,4; brecha 8 vs 9,1; impuestos al comercio exterior 6 vs 7,2; RIGI +30 vs +27), mora
  14,7→13,9 (era 14,6) y presión cambiaria «en el borde» (entró en rojo). Para diciembre: el editorial se
  escribe sobre la edición congelada, no sobre el diario.

- **Retirada el 2-dic a pedido de Luis** (audio del 2-dic y Santiago por WhatsApp): no se publica hasta
  tener su editorial. monitor.cigob.org volvió a octubre. La etiqueta quedó como `retenido-mensual-2026-11`
  (mismo commit `ffb315d3`, la foto no cambia) y `f10cb7f4` sacó 2026-11 del archivo. **Para republicar:**
  `git tag mensual-2026-11 ffb315d3 && git push origin mensual-2026-11`, `git revert f10cb7f4`, push a main
  (el push rearma la rama mensual). No usar «publicar» del workflow: congelaría con los datos de ese día.

- **Publicada el martes 1-dic** a pedido de Luis (audio del 30-nov: «publicar el martes, el lunes sale el
  ranking de gobernadores»; mismo rezago que octubre, sin IPC de noviembre ni Di Tella). Etiqueta
  `mensual-2026-11` en `ffb315d3`: datos de la corrida de la madrugada del 30-nov, congelados (ADR-0444).
  Verificado en monitor.cigob.org: «Edición Noviembre 2026» y `/archivo/2026-11/`. Antes se ensayó la
  publicación entera en un worktree (construir + datos + verificar), dos veces.
- **La corrida del 1-dic no publicó** (dos pruebas en rojo) y se arregló (`b92aa417` y `7554b4d6`, este último
  por la revisión de Codex): desequilibrio monetario en 75,0x salía naranja con la tabla diciendo «rojo
  desde 75,0» (el puntaje se redondea a un decimal; el color sigue saliendo del puntaje y la frase del «por
  qué» nombra bien el borde), y la prueba del piso de cobertura del ITCG pasó de 75 % a 70 % (dio 26 de 35;
  si vuelve a caer, revisar el piso, no bajar el número).
- **Rezago contra octubre (pregunta de Luis del 1-dic, «¿falta de publicación o de procesamiento?»).**
  Comparadas las dos ediciones publicadas: 37 cards con el mismo rezago, 9 con menos y **20 con un mes más**
  (Luis contó 13 contra el diario). Las 20:
  - **Nuestro, fuente publicada y no leída (arreglado el 1-dic; entra en la edición de diciembre, noviembre
    queda congelado):**
    - Saldo comercial y apertura comercial: el INDEC publicó octubre el 19-nov con el cuadro 1 del ICA en
      otro formato (un renglón por mes, el año sólo en enero) y `ica.py` lo rechazaba («año de la columna
      original no reconocido»). Lee los dos formatos; octubre: expo 10.061, impo 6.668 M USD.
    - Las dos de carne: Agricultura publicó octubre y el PDF de bovinos ahora sale de pdfplumber por columnas y
      con letras separadas. `consumo_carnes.py` lee ese formato; octubre: 45,26 kg/hab (los 20 meses
      anteriores coinciden con lo guardado; septiembre revisado de 45,81 a 45,83).
    - Términos del intercambio: el INDEC publicó el 3T-2026 el 3-nov y la API de datos.gob.ar seguía en el
      2T. Se completa desde la planilla del INDEC (ADR-0445); 3T: 143,86. Aparte: en 2018 la API trae una
      versión vieja de la serie (hasta 22 puntos menos); no toca la card.
  - **Nuestro, manual, sin hacer:**
    - **Hecho el 3-dic:** los 15 comunicados de noviembre codificados (`b0e77da6`; 14 en acuerdo, la UIA del
      Pacto Fiscal adjudicada crítica). Con noviembre cerrado, AFAC queda con 3 en la ventana y la industria
      pasa a ser la UIA sola (−0,45 → −0,333).
    - **Hecho el 3-dic:** alquiler de UdeSA de octubre (17,9 %) y noviembre (19,7 %) cargados (`88845ace`); la
      card pasa a octubre y noviembre entra con el IPC de noviembre.
  - **La fuente no publicó:** tipo de cambio real (el BCRA tiene el promedio mensual hasta septiembre y el
    diario hasta el 16-oct), libertad de opción en salud (Superintendencia en septiembre), meta de reservas
    con el FMI (la planilla SDDS de noviembre sale a fin de diciembre).
  - **Por frecuencia, esperable:** informalidad, ocupación (EPH trimestral), carga de la deuda de los hogares
    (semestral), homicidios y robos (anual), protocolo antipiquetes, siniestralidad, juicios laborales y
    jornadas no trabajadas.
  - **Verificado el 3-dic** en el diario: saldo comercial, apertura y las dos de carne en octubre; términos del
    intercambio en el 3T.

## 1. Abierto: decide Juan

- **Día de publicación del mes: ver cuál es el mejor (Juan, 25-nov-2026).** Dos criterios: el
  mercado y, lo más importante, el día en que ya están entregados más datos del mes. Ponderar
  los dos. Juan, textual: «ver que dia es el mejor dia para publicar, tanto por mercado como lo
  mas imporante ver el dia que tenemos mas datos entregados y ponderar liso». Se suma a la fecha
  fija sin decidir del punto (4) de abajo.
  **Investigado el 27-nov (para ver Juan; Luis lo volvió a pedir ese día).** Informe completo:
  `projects/informe_coyuntura/docs/261127_dia_de_publicacion/README.md`.
  - **Recomendación:** publicar el mes M el miércoles que cae entre el 21 y el 27 del mes
    siguiente, a las 9 h (si es feriado, el jueves).
  - **Por qué esa franja:** del 21 al 25 ya publicaron IPC, resultado fiscal, comercio exterior y
    pobreza, y en los 16 meses medidos el peso que llega no cambia. Además, no choca con el día del
    IPC ni con el ICG de la Di Tella.
  - **Noviembre:** con la regla sería el miércoles 23-dic, en plena semana de fiestas.
    Alternativas: martes 22-dic, o miércoles 16-dic, que sale sin fiscal ni comercio exterior.
    Se define con Luis.
  - **Tres arreglos — hechos el 27-nov (OK de Juan): ADR-0443 (fiscal desde la planilla de Economía e IPC de alimentos con respaldo del INDEC; las otras cuatro demoras ya estaban resueltas) y ADR-0444 (el mes publicado queda con los datos del día en que salió; la etiqueta va en el commit de la publicación). Falta elegir el día y la fecha de noviembre.** Eran:
    1. Leer el resultado fiscal directo de Economía y no de la API de datos.gob.ar, que se atrasa
       semanas: el de octubre lo publicó Economía el 16-nov y al 27-nov no había entrado.
    2. Revisar las demoras puntuales de los colectores:
       - IPC de septiembre, 7 días tarde;
       - IPC de alimentos de septiembre, 21;
       - comercio exterior de julio, 19;
       - EMAE de agosto, 13;
       - pobreza de septiembre, 28.
    3. Congelar los datos del mes el día de la publicación. Hoy `archivo.py` corta por período y el
       informe publicado se sigue llenando con lo que llega después.
- **Agentes autónomos del Monitor (Juan, 25-nov-2026).** **Vigía hecho el 3-dic (ADR-0446):** el aviso
  nocturno de #monitor-de-proyecto-de-gobierno suma las cards y dimensiones que cambian de color o se mueven
  1,5 de tensión. **Consejero de redes hecho el 3-dic:** tarea programada de Claude en la Mac de Juan
  (`~/dev/trabajo/CIGOB/consejero-redes/`, launchd `com.juan.consejero-redes`, 9:30): si el vigía ve cambios
  o sale un mes nuevo, escribe 2-3 borradores (X y LinkedIn) y se los manda sólo a Juan (su chat consigo mismo
  en el Slack de CiGob). No publica nada. Retoma la idea de los tres agentes de
  Luis (24-nov):
  - **Vigía:** tareas programadas que revisen todo el tiempo el Monitor y avisen cuando haya
    cambios significativos.
  - **Consejero de redes sociales:** propone posteos a partir del Monitor.
  Juan, textual: «hacer agentes autonomos cron jobs que revisen permanentenemente cambios
  significativos en el momitor, otro agente autonomo de consejero de redes sociales que haga
  propuestas de posteos en base al monitor etc».
- **Para proponer: canal de WhatsApp del Monitor y día fijo de publicación (Juan, 26-nov-2026).**
  Un canal de WhatsApp (los que se siguen, no una lista de difusión) donde se publica el
  informe de cada mes, además de las listas actuales. Va junto con el día fijo de publicación
  del primer punto. Salió de la investigación de SEO y tráfico del 26-nov: el pico de 132
  usuarios de la semana del 16-nov lo trajo la difusión, y después se volvió a 4-5 por día.
- **Para proponer: kit de prensa del mes (Juan, 26-nov-2026).** Cada vez que se publica el
  mes, una página con tres o cuatro hallazgos que se pueden contar (qué subió, qué bajó, qué
  cambió de color), cada uno con un gráfico descargable, el dato en CSV y la frase lista para
  citar. Va un mail o un WhatsApp corto a cada periodista con el hallazgo de su tema
  (economía, seguridad, política), no el mismo texto para todos. Así difunde la Di Tella su
  índice de confianza en el gobierno, y el 70 % de los periodistas pide que lo que le llega
  sea de su tema (Muck Rack, 2026). Sale de la misma investigación.

**Documento de Luis del 11-nov («Monitor CiGob: temas a resolver antes del lanzamiento»,
`docs/pedidos/originales/2026-11-11_Luis_…`).** Se repasa punto por punto con Juan antes de
tocar nada.

- **(1) Indicadores políticos «desactualizados». A resolver.** No son datos viejos: desde el
  5-nov votaciones.hcdn.gob.ar y datos.hcdn.gob.ar no contestan desde los runners de GitHub
  (ni desde la Mac; desde la torre sí, parece bloqueo a IP de afuera, sin confirmar). Los
  timeouts agotan los 10 min del colector político y lo que viene después (DNU, insistencias,
  rechazos) tampoco corre. Quedan en caché desde el 4-5-nov: eficacia legislativa, votos sobre
  bancas, desafíos, producción legislativa, comisiones caídas, más esos tres. Los apoyos
  sectoriales son otra cosa (comunicados sin codificar) y juicios laborales es rezago de la
  fuente. Para Luis: «no son datos viejos; desde el 5-nov los sitios de Diputados no responden
  a la corrida y eso frena al resto del cinturón; los apoyos esperan la codificación».
  **Estado al 13-nov:** la caída es general (check-host desde 8 países; la Cámara anuncia que
  rehace la plataforma), no un bloqueo. El colector ya no se cuelga (corte tras 2 fallas,
  05cf5f96) y quórum lee el índice nuevo (f92f4bf8). Insistencias y rechazos de decretos salen
  por el camino provisorio de las versiones taquigráficas (arreglado en e78ca7b8; primera
  corrida, la del 13-nov). Ningún espejo externo sirve (nahuelhds murió en 2019, datacp sólo
  leyes clave hasta 26-ago, datos.gob.ar y Wayback sin copias).
  **Decidido por Juan el 13-nov (reunión con Luis): eficacia legislativa, votos sobre bancas y
  comisiones se dejan así**, con su último dato y la fecha, hasta que vuelva la Cámara. No se
  suspenden.
- **(2) Advertencias que nombran indicadores retirados. A solucionar.** El campo `flags`
  (`generar_informe.py`, ~l. 389) lista comisiones_caidas, derrotas_legislativas y
  bloqueo_sostenido porque el colector los sigue calculando; no filtra retirados como sí filtra
  suspendidos. No se ve en el sitio (sólo snapshot, `output/informe.md` y BigQuery). Para Luis:
  «es una lista interna, no se publica; se corrige para que no nombre los retirados».
  **Hecho el 12-nov (7b468e8e, #102):** el aviso ya no incluye retirados ni de contexto.
  Verificado el 13-nov en el snapshot vigente: sólo nombra los 4 apoyos, eficacia, votos sobre
  bancas, insistencias y rechazos.
- **(3) Control de calidad en rojo. Cerrado (las corridas vuelven a publicar; 16-nov).** Lo que corta la corrida (11-nov falló
  por eso) es G2b sobre `pobreza_nowcast`: 15 días sin un fetch exitoso > tope 14. El
  colector `utdt_nowcast_pobreza` no puede parsear el último informe de Di Tella
  (`_179312591551796600.pdf`; probable cambio de formato) desde el 27-oct. El «ipc_total» del
  test es sólo el indicador de ejemplo que toma `test_una_demora_sola_no_bloquea`; falla porque
  el gate ya estaba bloqueado. Lo político (9/16) es DEMORA, no bloquea. Para Luis: «el
  control no lo frena el IPC sino el nowcast de pobreza de Di Tella, que cambió el formato del
  informe; se arregla el lector y vuelve a publicar».
- **(4) informe.cigob.org sin los últimos cambios. No es así; a solucionar el conector.**
  Verificado en vivo el 11-nov: título (#98), orden de portada (#100) y paleta con verde
  #1FAE4B (#97) están en informe.cigob.org; la rama `mensual` se rearmó a las 13:24, 2 min
  después del #100. La confusión la crea el conector de claude.ai (repo `cigob-landing`,
  `src/lib/monitor-reglas.ts`), que le dice que el sitio mensual toma los cambios «en la próxima
  publicación mensual»: eso vale sólo para datos; diseño, texto y método se ven en los dos al
  entrar (ADR-0359). Corregir esa regla. **Fecha fija de publicación mensual: para el equipo**
  (nunca se fijó; hoy informe.cigob.org muestra octubre). Para Luis: «los cambios de diseño y
  texto ya están en informe.cigob.org; lo que espera a la publicación del mes son sólo los
  datos. El asistente te explicó mal y lo corregimos».
  **13-nov:** la fecha fija de publicación sigue sin decidir (Juan: «para ver, aún
  pendiente»). Cuando se fije, va un `schedule` en `mensual.yml`.
  **14-nov (reunión con Luis):** el dominio cambia a «monitor» (en vez de informe.cigob.org);
  la publicación del mes, quizás el primer día hábil de cada mes.
  **15-nov:** monitor.cigob.org agregado en Vercel; código y redirección listos en la rama
  `dominio-monitor` (no publicar antes). Falta el registro A `monitor` → 76.76.21.21 en el DNS
  de Wix: el rol de Juan en el sitio no tiene «Dominios»; Juan pidió que lo carguen el 16-nov.
  Revisar también el repo `cigob-landing` (conector, mails del muro).
- **(5) El verde global depende de gestión. Decide el equipo.** Verificado: la portada
  muestra «Tensión general» 3,6 (verde ≤ 4), promedio simple 25 % c/u de la fase temprana
  (`config.py`, `FASE_TEMPRANA_ANIOS = 4`: rige hasta dic-2027, después 29/29/24/18). Sin
  gestión daría 4,3, amarillo. Opciones: publicarlo así, mostrarlo junto a los dos cinturones
  en amarillo, o no publicar un número global.
  **Resuelto el 13-nov (Juan):** con la escala de cuatro tramos iguales (ADR-0427, #104) el
  global pasa a amarillo; no se toca el peso de gestión.
- **(6) Gestión mide la agenda propia y tiene techos. Decide el equipo.** Verificado: 6 de 14
  en 100 (gasto de funcionamiento, FAL, RIGI, concesiones, asistencia directa, libertad de
  opción en salud) + antipiquetes 99; los seis pesan ~33 % del ITCG. Tres son hitos sí/no que no
  pueden bajar (FAL, asistencia, salud), concesiones es plan completo (100 % km), gasto (−28 %
  real) y RIGI (76 % de la promesa) pasaron el corte. Dos frentes: revisar techos e hitos, y el
  texto que explica que menos tensión = la agenda se ejecuta, no que el país esté mejor.
  **13-nov: para ver con Luis** (Juan). Llevarle las dos preguntas: qué hacer con los hitos
  cumplidos (siguen en 100, salen o se reemplazan) y el texto de la lectura de gestión.
  **14-nov (reunión con Luis):** los hitos y techos quedan como están; va la propuesta de
  texto (menos tensión = la agenda se ejecuta, no que el país esté mejor).
  **Hecho el 15-nov:** frase agregada en «Qué expresa» de la página de gestión.
- **(7) Reservas en verde por fórmula propia. Decide el equipo.** Verificado: 10.725 = SDDS
  estricto 7.465 + Tesoro 1.125 + tramo II.1 3m–1a 2.136 (sep-2026), 725 sobre el corte de
  10.000; SDDS solo = 7.465, amarillo. Fórmula decidida en ADR-0005 y explicitada en ADR-0286;
  la ficha ya la justifica y la contrasta (BCRA ~11.700, Criteria −1.940, FMI ~−7.000), pero la
  card muestra sólo 10.725. Decidir: mostrar también la medición estricta en la card, o cambiar
  la fórmula que fija el color.
  **Reunión con Luis del 13-nov — dos indicadores nuevos en macro:**
  **Decidido (Juan, 13-nov): se suman los dos indicadores**, además de la card actual de
  reservas; eso responde el punto 7.
  - Reservas brutas menos depósitos en dólares menos préstamos en dólares (los encajes de
    los depósitos en dólares están dentro de las brutas). Ver de qué serie del BCRA sale.
  **Hecho el 13-nov (ADR-0428):** tres cards en estabilidad monetaria, 1,81 % c/u:
  reservas brutas (API BCRA), reservas netas estrictas como las consultoras (escala
  recalibrada con 60 planillas SDDS 2017-2023 recuperadas del Internet Archive) y meta del
  FMI (+8.000 en 2026, prorrateada; junio con el resultado oficial). **Para Luis:**
  confirmar si quería la card de reservas brutas aparte (su texto dice «existe indicador»)
  y el reparto en tercios del peso.
  **14-nov (reunión con Luis):** pesos dentro del bloque de reservas: brutas 30 %, netas
  30 %, compromiso de compras con el FMI 40 %. La idea es que los tres computen como uno
  solo al final; revisar bien cómo entra al índice (sin doble conteo ni rarezas).
  **Hecho el 15-nov:** 30/30/40 y las tres como un bloque (si falta una, su peso queda entre
  las otras), ADR-0428.
  - Cumplimiento de la meta de acumulación de reservas acordada con el FMI (compras de
    reservas contra la meta del programa). Ver de dónde salen la meta y el dato (revisiones
    del FMI, BCRA) y cada cuánto se actualizan.
- **(8) Dos alquileres con colores opuestos. Ya decidido, no se reabre.** Se discutió en la
  reunión del 26-oct y quedan los dos (ADR-0386): INDEC mide contratos vigentes, UdeSA–ML los
  avisos nuevos; las cards lo dicen desde el 7-nov. Para Luis: «ya decidido en la reunión del
  26-oct: quedan los dos porque miden cosas distintas, contratos vigentes y avisos nuevos. Las
  tarjetas lo dicen desde el 7-nov».
- **(9) Mismo IPC, distinto color. A solucionar (presentación).** Macro: `ipc_total` 1,93 %
  mensual con cortes fijos 1/2/3 % → amarillo. Impacto social: la card de `ipc_alimentos`
  muestra «2,0 % mensual» pero el color sale de `itvc_alimentos` (ADR-0033: comida contra IPC
  general, base 4T-2023 = 107,5 → verde). La card muestra un dato y pinta otro. Arreglo: que la
  card muestre el dato que define el color (precio relativo de la comida) o lo explique al lado
  del 2 %. Para Luis: «no miden lo mismo: macro mide la inflación del mes; impacto social, si la
  comida se encareció más o menos que el resto desde fines de 2023. La tarjeta no lo mostraba y
  se corrige».
  **13-nov (Juan): dejarlo para proponer** (llevarle a Luis la propuesta: la card muestra el
  precio relativo de la comida, que es lo que pinta, con la inflación del mes al lado).
  **14-nov (reunión con Luis):** la card muestra el porcentaje por encima del IPC (cuánto
  más subió la comida que el IPC general).
  **Hecho el 15-nov (ADR-0430):** la card muestra −7,2 % frente al IPC general desde fines de
  2023; la inflación del mes va en el detalle.
- **(10) Base del índice social y amarillo con 101,5. Para ver; a Juan le parece razonable como
  está.** Verificado: 5 − (101,5 − 100) × 0,2 = 4,7, amarillo. La base oct-dic 2023 la pidió
  Luis el 3-nov para todo el cinturón; pobreza, mora y carga de deuda van con niveles fijos
  (ADR-0425). «Igual que al inicio del mandato» = tensión moderada a propósito; el verde
  empieza en 105 y la página lo explica desde el 7-nov. Para Luis: «la base fines de 2023 es
  la que pediste el 3-nov para todo el cinturón; pobreza, mora y carga de deuda ya van con
  niveles fijos. Quedar igual que al inicio del mandato es tensión moderada a propósito, y la
  página lo explica».
  **13-nov (Juan): se usa la escala nueva de Luis (ADR-0427) y se adaptan todos los textos
  desactualizados** — hecho en rama worktree-agent-a25493f8cbab1be48 (608674f8), sin publicar.
  Corrigió 4 tablas/colores que salían mal publicados. Quedan para mostrar a Juan al cierre:
  matriz TCR×términos (esquina 50 en el borde), insistencias/rechazos con 2 eventos pasan a
  naranja, capacidad prestable con 0 pasa a amarillo, palabras de lectura del índice social vs
  colores, eje de la evolución del índice social (80-110) sin verde.
  **14-nov (reunión con Luis):** revisar por qué cambia cada color con la escala nueva y
  que el cambio tenga sentido; ejemplo, decretos.
  **Revisado el 15-nov:** 23 de 67 cambian, casi todos por el verde más angosto. Arreglados:
  vetos/decretos derogados con 2 casos vuelven a amarillo; la lectura en palabras del índice
  social sale del color; eje de su evolución 80-120. Se dejan: capacidad prestable (mes típico
  = amarillo, mismo criterio que el índice social), matriz TCR (las cuatro esquinas conservan
  su color).
- **(11) Rojos en un cinturón estable. A solucionar (texto).** Verificado: político 3,2 verde
  (ITCP 68,0) con `ratio_dnu` (9,7 % del peso) y `transferencias_no_automaticas` (8,2 %) en
  rojo, ambos en 10/100; el resto (82 %) promedia ~80, sin los rojos el ITCP rondaría 80. Tres
  que suben el promedio están en caché por el punto 1 (insistencias y rechazos en 100,
  eficacia 70,5). Arreglo: una línea en la card del cinturón que nombre los rojos y cuánto
  restan. Para Luis: «es un promedio ponderado: los dos rojos pesan 18 % y bajan el índice de
  ~80 a 68, pero no alcanzan para sacarlo del verde; la tarjeta lo va a decir».
  **Decidido en la reunión con Luis del 13-nov:** `ratio_dnu` sale por ahora (lo sacaron
  Luis y Marcos) y `transferencias_no_automaticas` también sale por ahora. Con eso la línea
  sobre los rojos de la card del cinturón queda sin objeto mientras sigan afuera. Pendiente:
  sacarlos del índice político (ADR + ficha + pesos del resto).
  **15-nov:** ya estaban suspendidos desde el 12-nov (ADR-0426, pedido por claude.ai). Juan
  decidió que el 25 % del decreto pase entero a eficacia (55/20/12,5/12,5), ADR-0429.
- **(12) Dimensión crítica sin alerta. A solucionar.** Verificado: `vulnerabilidad` 82,2 < 85
  (`critica: true`), mora 14,61 % rojo, carga 24,1 % naranja. Sin alerta a propósito (la única
  alerta automática es la multicinturón), pero ADR-0020 manda señalarla: borde y barra en rojo
  + chip «Dimensión crítica: el promedio del índice no la compensa». El chip no existe en el
  código ni en el sitio; sólo queda un contorno rojo de 1,5 px en el genoma de la portada
  (`dashboard.css` `.is-critica`). Reponer el aviso en la card del cinturón y en la de la
  dimensión. Para Luis: «la regla existe: una dimensión crítica no cambia el color del
  cinturón, pero se tiene que avisar en la tarjeta. Ese aviso se había perdido y se repone».
  **Decidido 13-nov (Juan): se repone** en la card del cinturón y en la de la dimensión, y la
  dimensión es crítica cuando está en rojo según la escala de Luis (ADR-0427: < 87,5 en el
  índice social, < 25 en los 0-100). Se hace en la tanda final, sin corrida en el medio.
  **Hecho el 15-nov.**
- **(13) El índice social no se corrobora afuera. Ya decidido.** La validación externa no se
  muestra en la página desde el 10-oct (ADR-0351, Juan); sigue sólo en el snapshot como control
  interno, y de ahí la leyó el conector de Luis. Para Luis: «la validación externa no se publica
  desde el 10-oct; queda como control interno. Lo que leíste es del archivo de datos, no de la
  página».
- **Conector de claude.ai — hecho el 11-nov (cigob-landing b18b410).** Dos reglas generales en
  sus instrucciones: lo publicado es sólo lo que se ve en la página (comprobar en el seguimiento
  diario antes de afirmarlo) y antes de marcar un problema o proponer un cambio se buscan los
  ADR (si hay, se cita y se explica; reabrir no es un error). Corregidas además las tres frases
  que decían que informe.cigob.org toma los cambios recién en la publicación del mes (cierra la
  parte del conector del punto 4).
- **(14) Fechas muy dispares bajo «noviembre 2026». A solucionar.** Verificado: homicidios,
  robos y antipiquetes a dic-2025; informalidad, ocupación EPH, carga de deuda y términos de
  intercambio a abr-2026 (rezago propio de fuentes anuales/trimestrales). En la página del
  cinturón las cards van `compacto` (`IndicadorTile.astro`, rediseño de ago-2026) y no muestran
  la fecha: sólo el modal. Arreglo: el mes del dato en chico junto al valor en la card compacta.
  Mencionar las fechas en la lectura del mes: sugerencia para Luis (el texto es suyo).
  **Decidido 13-nov (Juan): NO se agrega la fecha a la card compacta**; la fecha está en el
  modal. Verificado que todos son el último dato publicado por su fuente (SNIC 2025 salió el
  1-jun-2026; DP anual 2025; IEF 1S-2026; EPH y términos del intercambio 2T-2026). A arreglar
  en la tanda final: el detector de años nuevos de piquetes apunta a
  diagnosticopolitico.com.ar/monitoreos-politicos, que da 404.
  **Reunión con Luis del 13-nov:** homicidios, robos y protocolo antipiquetes llegan a
  dic-2025, casi un año atrás. Buscar si hay fuentes más actualizadas para los tres
  (provinciales, mensuales, otro organismo) antes de quedarse con las anuales.
  **Investigado el 15-nov:** no hay fuente oficial mensual de 2026 para ninguno (Santa Fe
  publica homicidios mensuales, sólo provincia). Detector de piquetes arreglado: Diagnóstico
  Político rehízo el sitio; ahora mira sitemap e /insights.
- **(15) Apoyos sectoriales por codificación de prensa. A solucionar (muestra).** El método ya
  está publicado en cada descripción; la codificación es manual doble ciega (no la hace una
  máquina). Falta mostrar el tamaño de muestra: el snapshot trae `comunicados_ventana`,
  `apoyos_ventana` y `criticas_ventana` y la web no los usa. Hoy (12 meses): industria 14
  (4/10, −0,45), comercio 4 (4/0, +1,0), campo 54 (13/41, −0,15), construcción 5 (3/2, +0,2).
  Arreglo: mostrar N, apoyos y críticas en la card o el modal. Comercio +1,0 ya se le explicó a
  Luis el 7-nov (punto 18): los 4 respaldan al Ejecutivo; sus críticas fueron a Congreso,
  provincias y Justicia.
  **Reunión con Luis del 13-nov:** revisar también los apoyos de las cámaras empresarias
  (industria, comercio, campo, construcción). Hoy están desactualizados porque hay 26
  comunicados sin codificar, y las muestras son chicas (comercio 4, construcción 5).
  Además, explicar bien la metodología en la página (qué se cuenta, cómo se codifica un
  comunicado como apoyo o crítica, la ventana de 12 meses y cómo se llega al número).
  **Decidido 13-nov (Juan):** (1) codificar los 26 pendientes ya (en curso, dos codificadores
  ciegos + adjudicación); (2) muestras chicas: se aceptan como están; (3) en el detalle va la
  METODOLOGÍA (cómo se mide), no conteos; decir que los comunicados se revisan a mano, sin
  mencionar IA.
  **Hecho el 15-nov:** 26 + 2 codificados; metodología en el detalle de las cuatro cards; sin
  menciones a IA en descripciones ni fichas.
- **Reunión con Luis del 13-nov — footer:** el enlace «Marco metodológico» pasa a llamarse
  «Marco conceptual». **Hecho el 13-nov** (Footer.astro; la sección de destino ya se titulaba «El marco conceptual»).
- **Reunión con Luis del 13-nov — pestaña «Equipo»:** agregar una pestaña nueva con el equipo.
  Falta que pasen quiénes van, con qué cargo o rol y si llevan foto o bio. Es un cambio de
  navegación: lleva ADR y evento de GA.
  **14-nov (reunión con Luis):** el texto lo pasa Luis; van los que trabajan en el Monitor.
- **(16) Nombre en la pestaña y al compartir.** El título de la portada dice «Monitor del
  gobierno del presidente Milei.» (#98); la pestaña, el pie y cada página de cinturón dicen
  «Monitor del Plan de Gobierno · CiGob» (`Layout.astro` `<title>`). **Nombre: decide el
  equipo.** **A solucionar:** el sitio no tiene etiquetas Open Graph/Twitter (sin imagen,
  descripción ni título para la vista previa de un link en WhatsApp, LinkedIn o X); armarlas
  con el nombre que se elija.
  **Hecho el 15-nov:** etiquetas Open Graph/Twitter e imagen con «Monitor del Plan de Gobierno ·
  CiGob».
  **Decidido 13-nov (Juan): «Monitor del Plan de Gobierno · CiGob»** en la pestaña y en la vista
  previa al compartir (Open Graph/Twitter). Se hace en la tanda final.

**Revisión de Luis (3-nov, Word «261103 Pendientes revisada por Luis», por WhatsApp):**
«amarillos cambiar, verdes la próxima». Los números entre paréntesis son los de esta lista.

- **Cambiar ahora (amarillo):**
  - DNU por ley (7) pasa a poder legislativo.
  - Cobertura judicial (8) pasa a legislativo, y legislativo suma el 16 % entero de la
    dimensión que desaparece.
  - Producción legislativa (1): sacarla, sin alternativa.
  - Votos ajenos (5 y 6): sólo Diputados, con la escala 129/119/109. **En un mes sin votación
    queda el puntaje de la última votación.**
  - Transferencias no automáticas (2): revisar el dato y su historia previa.
  - «Sector empresarial» (9).
  - RIGI (18): cortes contra una meta esperada de inversiones.
  - IVA + cheque (3) en cuentas fiscales: el peso y la escala con historia previa «lo calcula la IA».
  - Ítem 10: Luis lo rotuló **«Alquileres»**, no el gráfico de impacto social. Pide pasarlo a
    base oct-dic 2023 y revisar el empalme INDEC / Di Tella.
  - Pobreza (11): verde con 15 % o menos, tomando a Uruguay como aspiración. Siguen faltando
    los otros cortes.
  - kg en el hover de carne (12).
  - Mora (15) y carga de la deuda (16).
  - Victimización (17): está en amarillo, pero el texto dice «para la próxima». Hay que
    preguntárselo a Luis.
- **Para la próxima (verde):**
  - Los dos de carne puntuando igual (13).
  - Presión de precios (14): falta salud, y la ponderación alimentos / servicios públicos
    escribió «para la próxima publicación».
- **Sin cambios:** alineamiento por provincia (4) «se deja como está». No se suma Diputados.

1. **Producción legislativa: puede salir; buscar una alternativa** — **Hecho el 4-nov (ADR-0422):** suspendida, se sigue calculando; la alternativa queda abierta. (Juan, 3-nov). Hoy: 31
   leyes sancionadas en 12 meses, 45,8 puntos, amarillo, 3,8 % del peso. Además cuenta leyes
   sancionadas mientras decretos por ley cuenta leyes publicadas (lo marcó Luis el 26-oct).
   Estado: relevar alternativas antes de sacarla.
2. **Transferencias no automáticas: verificar el dato** (Juan, 3-nov: «no me convence
   mucho»). **Verificado el 4-nov:** reconstruido desde Presupuesto Abierto, coincide con IARAF (−81 %). El Fondo de Fortalecimiento Fiscal de PBA (19 % de la base; sin él −76 %, sigue rojo) se deja en la base (Juan, 4-nov). **Cerrado:** anotado en ADR-0397. Hoy: −82,1 % real frente a 2023, 10 puntos, rojo, 8,2 % del peso (ADR-0378 y
   0397). Revisar que esté bien construido y que correlacione con la historia previa.
3. **Recaudación de IVA y cheque vuelve, en cuentas fiscales** — **Hecho el 3-nov (ADR-0421):** 20 % de cuentas fiscales (50/30/20), cortes ±10,7/±21,4 de dic-2017 a nov-2023. (Juan, 3-nov: «sumémoslo de
   vuelta»; esta vez en la dimensión cuentas fiscales, no en actividad). Salió el 26-oct
   (ADR-0368) a pedido de Luis por repetir al EMAE (r = 0,84) dentro de actividad. Se sigue
   calculando oculta (`actividad_tributaria`), así que el dato está. Para hacerlo: ADR nuevo que
   reemplace a 0368, peso dentro de cuentas fiscales, y escala con cortes de la historia previa
   como el resto (ADR-0404; la de 0329 se había calibrado sobre 2017-2026, mandato incluido).
4. **Alineamiento por provincia: sumar Diputados** — **Cerrado:** Luis, «se deja como está» (3-nov). (Juan, 3-nov). Hoy
   `alineamiento_senadores_prov` mira sólo el Senado: 61,6 % de los votos de senadores que no
   son de La Libertad Avanza alineados con ella, 80 puntos, 6,1 % del peso (alianzas
   territoriales; ADR-0400 y 0402). Sumar los diputados por provincia.
5. **Votos ajenos al aprobar leyes: promedio del mes, no de 12 meses** — **Hecho el 4-nov (ADR-0423).** (Juan, 3-nov). Hoy
   `votos_sobre_bancas` promedia 12 meses: 22,3 % de las bancas (Diputados 18,5 % con 12
   votaciones, Senado 29,3 % con 12), 8,1 % del peso (cohesión; ADR-0376). Con cerca de una
   votación de ley por mes y cámara, hay que definir qué muestra un mes sin votaciones (receso
   de enero y febrero incluido).
6. **Votos ajenos: sólo Diputados, sin Senado, y revisar los límites** — **Hecho el 4-nov (ADR-0423):** diputados a favor, >129 verde · 119-129 amarillo · 109-<119 naranja · <109 rojo. (Juan, 3-nov). Si la
   ley se aprueba, siempre hace falta un mínimo de votos ajenos, y eso da verde casi seguro.
   Con mayoría absoluta, el piso en el Senado es (37 − 21 de LLA) / 72 = 22,2 %, por encima del
   corte del verde (18 %): el Senado da verde por construcción. En Diputados el piso es
   (129 − 94) / 257 = 13,6 %. El origen del Ejecutivo sí está medido (ADR-0376): en el Senado
   por el expediente (`PE`/`JGM`) y en Diputados cruzando el Orden del Día con el dictamen y el
   catálogo de proyectos del Ejecutivo; hoy quedan 3 votaciones con origen sin confirmar.
   **Escala propuesta por Juan (3-nov):** medir la cantidad de diputados que votaron a favor
   de la ley (no los votos ajenos como % de la cámara). Más de 129 → verde · 119 a 129 →
   amarillo · 109 a 119 → naranja · menos de 109 → rojo. Falta definir de qué lado cae el
   borde exacto (129, 119, 109). **Juan (4-nov): va tal cual la propuesta de Luis** (sólo
   Diputados, promedio del mes, sin votación queda el puntaje de la última).
7. **Decretos de necesidad y urgencia por ley: tiene que ir en poder legislativo** — **Hecho el 3-nov:** el mes rehecho marca el método vigente y octubre ya lo puntúa en legislativo. (Juan,
   3-nov). En el cálculo (`informe.json`) `ratio_dnu` ya figura en la dimensión
   `poder_legislativo`; revisar dónde aparece en otro lado (página, ficha, agrupación de
   tarjetas) y moverlo ahí.
   **Causa encontrada (3-nov): es un error del informe mensual, no del diario.** Desde
   ADR-0415, `ratio_dnu` sólo puntúa si trae la marca `metodo` del cálculo nuevo
   (`politica._valor_itcp`). Al rearmar el mes, `archivo.cortar_indicadores` copia sólo
   `CAMPOS_CARD` (valor, unidad, fuente, fecha, dimensión…) y la marca se pierde. Resultado en
   informe.cigob.org (octubre): la tarjeta sale con 2,643, pero queda fuera del índice político
   (el índice se renormaliza sin ella) y por eso aparece sin dimensión. El diario está bien.
   Arreglo probable: sumar `metodo` a `CAMPOS_CARD` en `scripts/archivo.py`, con un test, y
   rearmar la rama mensual. El índice político de octubre publicado va a cambiar.
8. **La dimensión poder judicial se va; cobertura de cargos judiciales pasa a poder
   legislativo** — **Hecho el 4-nov (ADR-0422):** legislativo 38,71 %, adentro eficacia 30 · DNU 25 · cobertura 20 · vetos 12,5 · derogados 12,5. (Juan, 3-nov). Hoy poder judicial tiene sólo `cobertura_judicial` (73,61 %,
   61,5 puntos) y pesa 16,13 % del índice político (ADR-0374). Al moverla, definir el peso de
   la cobertura dentro de legislativo y qué pasa con el 16 % de la dimensión que desaparece
   (repartirlo entre las otras cinco o sumarlo a legislativo). ADR nuevo que reemplace a 0374.
   **Juan (3-nov): darle más peso a la dimensión poder legislativo** (hoy 22,58 %). Falta
   definir cuánto. Opción que planteó: que el 16,13 % de poder judicial pase entero a
   legislativo (22,58 + 16,13 = 38,71 %, las otras cuatro dimensiones sin cambios).
9. **La dimensión «Sector privado» pasa a llamarse «Sector empresarial»** — **Hecho el 3-nov (ADR-0420).** (Juan, 3-nov). Sólo
    el nombre: industria, comercio, campo y construcción siguen igual. Cambiar en el sitio,
    fichas, textos y manuales.
10. — **Hecho el 4-nov (ADR-0424):** el gráfico arranca en el 2S-2023; el empalme no tiene sesgo fijo y queda sin ajuste. **Impacto social: el gráfico no está en base al 4T-2023; revisar cómo se empalman las series
    del INDEC y de la Di Tella** (Juan, 3-nov). **Juan (4-nov): es el gráfico de pobreza**
    (la tasa semestral del INDEC y el nowcast mensual de la Di Tella). Llevarlo a base oct-dic 2023 como el resto. Las
    series del INDEC y de la Di Tella se quedan (corrección de Juan): ver cómo se empalman y si
    necesitan algún ajuste para ser comparables.
11. — **Hecho el 4-nov (ADR-0425):** verde ≤20 · amarillo ≤30 · naranja ≤40 · rojo. **Para Luis: Juan corrió su verde de 15 a 20.** **Pobreza: colores con cortes fijos, como la inflación** (Juan, 3-nov; igual que ADR-0367,
    los cortes de Luis para la inflación). Juan: «15 sería verde» (pobreza de 15 % o menos en
    verde). Faltan los cortes de amarillo, naranja y rojo. **Juan (4-nov): los definimos
    nosotros**, no se esperan de Luis.
12. **Consumo de carne: en el hover del gráfico, además del índice, el consumo en kg** — **Hecho el 3-nov.** (Juan,
    3-nov). Kilos por habitante del mes de SAGyP (la serie que puntúa, ADR-0392), junto al
    valor del índice.
13. **Los dos indicadores de carne miden cosas distintas: revisar si deben puntuar igual** — **Cerrado (Juan, 16-nov: «ya está»).**
    (Juan, 3-nov). Uno es aspiracional (la carne vacuna como bien deseado) y el otro es
    material/nutricional (la proteína que efectivamente se come). Revisar cómo puntúa cada uno
    (peso, escala, dimensión) y si tiene sentido que pesen lo mismo.
15. **Mora: cortes fijos basados en análisis comparado, no sólo contra 2023** — **Hecho el 4-nov (ADR-0425):** 5 · 8 · 12 %. (Juan, 3-nov).
    **Juan (4-nov): investigar países similares y comparables** (vale también para la carga
    del servicio de la deuda, 16).
    Compararla con 2023 engaña porque entonces casi no había crédito, y la mora era baja por
    eso. Fijar los cortes de color con niveles de referencia de otros países o de otros
    períodos argentinos con crédito, declarados como convención.
16. **Carga del servicio de la deuda: igual que la mora** — **Hecho el 4-nov (ADR-0425):** 15 · 20 · 30 %. (Juan, 3-nov). Cortes fijos basados
    en análisis comparado, no sólo contra 2023, por el mismo motivo: en 2023 casi no había
    crédito.
18. **RIGI: revisar los cortes de color** — **Cerrado (Juan, 16-nov):** la vara es de Marcos y queda así. (Juan, 3-nov: «a mí no me cierra»). **Hecho el 3-nov
    (ADR-0419)**: Marcos definió la vara, lo aprobado contra la promesa de US$ 100.000 M (76,2 %,
    verde). La escala de ADR-0406 sigue igual; falta que Juan o Marcos confirmen si los cortes
    sirven para la promesa.

**Reunión del 20-nov.**

- *(Hecho el 25-nov, ADR-0438.)* El muro deja pasar a los agentes de IA que se identifican (ChatGPT
  en la nube, Google-Agent, Manus, Claude Cowork y todo navegador automatizado). Los que leen sin
  navegador ya pasaban. Claude in Chrome, Comet y Grok no se distinguen de una persona: pasan con la cruz.
- **[J] Sección de preguntas frecuentes (FAQ)** (Juan, 20-nov). Espera la lista de preguntas de Juan (25-nov).
- **Indicadores de consumo de los hogares (Juan, 4-dic-2026). Recolectándose, sin mostrar (ADR-0447).** 32
  series en `data/vida/consumo/`: luz, gas, GNC, naftas y gasoil, garrafa, SUBE, ISSP, mayoristas, shoppings,
  consumo privado, internet y móviles, yerba, vino, medicamentos, ICP-UP, pagos con tarjeta, CAME, CAC y OCLA
  (automáticas desde el 1-ene), y de carga manual Scentia y NielsenIQ. **Falta decidir con Luis** cuáles se muestran y cómo: tarjeta de
  contexto (no mueve el índice) o componente (luz, gas, naftas y transporte son hoy el control del ITVC,
  ADR-0163). **Mensual:** cargar a mano las dos manuales (cada JSON trae la url de cada mes; **noviembre cargado el 1-ene**, la garrafa sigue en septiembre) y actualizar la garrafa desde la Mac, porque datos.energia.gob.ar no acepta conexiones de GitHub (7-dic-2026): en `projects/informe_coyuntura`, `.venv/bin/python -c "import sys; sys.path.insert(0,'tests'); from consumo_carga import cargar; from datetime import date; a=cargar('consumo_archivos'); print(a.glp(a.abrir_http, a.reg.DIR, date.today()))"`.

## 2. Esperan a otro

1. **Bancos (ADEBA, ABA, ABAPPRA):** clasificados pero fuera de la postura empresaria por no
   llegar al mínimo de 4 comunicados con postura dirigidos al Ejecutivo nacional en 12 meses
   (ADR-0391). **Revisado el 16-nov:** desde el último codificado (25-feb-2026) publicaron un solo
   comunicado, conjunto ADEBA-ABA del 4-nov («Los bancos anticipan cómo se podrá operar durante
   el fin de semana largo»), aviso operativo sin postura. Siguen en 3 (9-ene, 18-feb y 25-feb de
   2026), que salen de la ventana a principios de 2027.

## 3. Práctica editorial

- **Antes de publicar cada lectura del mes de gestión** (Luis, revisión de gestión 26-oct, 3.8): mirar qué indicador explica el cambio antes de titular «la gestión mejora/empeora» (con reforma del Estado en 100, casi todo el movimiento viene de la brecha y la alícuota). Es una práctica editorial, no un cambio de código.

## 4. Próxima versión (no son pendientes de esta)

Decidido por Juan el 16-nov: lo que sigue va para la próxima versión del Monitor.

14. **Presión de precios: falta salud, y revisar la ponderación de alimentos contra servicios
    públicos** (Juan, 3-nov). Sumar un indicador de precios de salud (por ejemplo, el capítulo
    salud del IPC o las cuotas de prepagas) y revisar cuánto pesa la inflación de alimentos
    frente a la canasta de servicios públicos.
17. **Inseguridad: revisar la ponderación y la referencia de los cortes** (Juan, 3-nov).
    **Juan (4-nov): para la próxima, no ahora.**
    Revisar cuánto pesa, y decidir si los cortes se fijan comparando con países similares o
    se dejan como están hoy (victimización rebaseada al 4T-2023, ADR-0393).
- **Victimización** (Universidad Torcuato Di Tella): no publica desde el informe de julio; el sitio
  la marca desactualizada sola a los 150 días.
- **Mensual, a mano:** alquiler de UdeSA – Mercado Libre (cargar el PDF de octubre, ADR-0386 y
  0411) · prensa y Presidente (`scripts/prensa_presidente.py --mes AAAA-MM --lotes DIR`, unos
  4 GB de BigQuery, y los dos lectores sobre el lote; el indicador se retoma en oct-2027) ·
  padrón de ARCA (semanal en la fuente; se baja una vez por mes como archivo, sin publicarlo,
  ADR-0412).
- **Cuando aparezca:** convenios colectivos, todavía sin lista publicada.

Adjudicaciones (no deciden ningún puntaje):
- 69 desacuerdos del campo (los 13 que decidían el puntaje ya los adjudicó, ADR-0384).
- 42 de las cámaras nuevas (construcción 40, bancos 2).
- 818 de la prensa, sólo si el indicador se retoma (oct-2027). Datos en
  `data/politica/prensa_presidente_*.json`; con Milei el tono sigue los escándalos y acompaña a la
  confianza de la UTDT (r −0,42); 6.800 títulos de Milei y 1.632 de Macri y Fernández, dos lectores
  ciegos, acuerdo 90 % (kappa 0,82).

Ideas (nada de esto se arranca solo):
- **Elasticidad empleo-producto** (EMAE × SIPA por sector; Luis, septiembre; punto 18).
- **Historia de la carne vacuna antes de oct-2023** (hoy el gráfico arranca ahí): ediciones
  viejas de Internet Archive, o la copia de 2023 ajustada por población. No cambia puntajes.
- **Serie de empleadores como contexto:** no hay serie pública de inscriptos sin personal con
  historia a 2023. Lo más cercano: Boletín anual de Seguridad Social de ARCA, cuadro 3.1
  (empleadores con al menos un empleado): 537.678 en dic-2023, 519.531 en dic-2025 (−3,4 %),
  hasta un año de rezago; OEDE anual 573.008 (2023) → 558.317 (2024). Podría ir en la
  explicación de otra tarjeta sólo si puntúa.
- **Consumo por canales de Scentia** (Luis, a futuro).

---

## 5. Hecho

- Resueltos el 3-nov, quedan como están (Juan): escala de piquetes (convención declarada),
  empleo sin sumar trabajo registrado total ni desocupación, alquiler del INDEC se queda, y el
  planteo de Marcos sobre qué mide el RIGI (lo de hoy sobre sus cortes sigue abierto, punto 18).

- Internos, 1-nov: los dos comentarios del bloque C (itcp.py «CAC y CAME»; procedencia_anclas.py,
  recaudación «en torno al cero») corregidos, y `verificacion_remediacion.py` al día (decretos con
  ADR-0415, saldo empresario vuelto por ADR-0310, IAF fuera por ADR-0378): pasa.

- Decretos por ley sin tratados y con todos los DNU (ADR-0415, f1d1a6a2; Juan: «Aplicarlo», 29-oct). Ley 26.745 (BID) contada como no tratado (Juan, «Sí»). Se dejan los DNU de rutina; los delegados no se suman.
- Vetos insistidos (Marcos, 31-oct, «3 insistencias Congreso quebraron veto MILEI»): el registro tiene las mismas tres (Discapacidad 4-sep-2025; Universitario y Garrahan 2-oct-2025). La tarjeta da 0 porque cuenta 12 meses y ya salieron de la ventana. Juan, 1-nov: se dejan los 12 meses y se le explica a Marcos.
- Revisión de gestión de Marcos (30-oct): litigiosidad, insistencia y decretos derogados «está bien». Cortes: «Por qué importa» con el texto de Marcos. FAL: se deja como está (Juan, 30-oct); el 54 del mensual es el corte a septiembre, con 3 de 5 hitos.
- Gasto de funcionamiento: los sueldos se quedan (Juan, 29-oct: «yo diría que no»); la ficha ya lo declara.
- Rótulos de los alquileres: «Alquiler real (INDEC)» y «Alquiler real (Universidad de San Andrés – Mercado Libre)» (Juan, 29-oct; commit 2dff1ea3).

- Excel v7 de gestión y mensaje a Marcos: enviado por Juan («ok listo ya le pasé», 28-oct).

### 26-oct
- Textos y rótulos sin mover números (ADR-0366): color explicado, siglas en rótulos y unidades,
  «5e+06», fichas de macro y gestión, escala de expectativas, escalas declaradas, textos en llano,
  datos viejos de la ficha del índice, rótulos de gestión y político. Dos datos de Luis no se
  usaron por falsos: el protocolo no está anulado (la Cámara revocó la nulidad) y el pico del costo
  del Tesoro fue 33,8 % (ago-2025), no 58,8 %.
- Inflación con los cortes de Luis (ADR-0367) · sale IVA y cheque (ADR-0368) · juicios de la
  Justicia del Trabajo al índice (ADR-0365) · Fondo de Asistencia Laboral a cinco hitos
  (ADR-0370) · libre elección en salud por hitos (ADR-0371).
- Sale la brecha de obra pública, sector privado queda con la UIA (ADR-0372) · «Ingresos y
  consumo» se parte en dos (ADR-0373).
- Riesgo país no entra (cerrado, reunión del 26-oct). Reunión Juan–Luis del 26-oct, documento de
  las 21:00: cohesión se mantiene, salud, Excel confirmados.

### 27-oct
- Poder judicial sólo con cobertura de cargos (ADR-0374) · competitividad: dos tarjetas y el cruce
  en la dimensión (ADR-0375) · votos sobre bancas en cohesión, 22,1 % (ADR-0376) · vetos
  insistidos y decretos derogados reemplazan quórum y desafíos (ADR-0377) · transferencias no
  automáticas (ADR-0378) · juicios por riesgos del trabajo de vuelta (ADR-0379) y reemplazados por
  la siniestralidad como pidió Marcos (ADR-0385).
- Postura empresaria: comercio (ADR-0380), campo (ADR-0384), construcción y autopartistas
  (ADR-0391; bancos fuera). Propuesta de Luis de un solo modelo de lenguaje: descartada.
- Empleo con tasa de ocupación de la EPH (ADR-0383) · alquiler real de UdeSA (ADR-0386) · padrón de
  ARCA como dato (ADR-0389; superado el 29-oct por ADR-0412) · fichas sin cifras fijas, reservas
  contrastadas, revisión macro de Luis anotada punto por punto.
- Cuentas fiscales y Sector externo en dos dimensiones (ADR-0387) · jornadas no trabajadas con
  escala de percentiles previos, 100 → 87 (ADR-0388) · conflictividad con cortes de 2020-2023,
  63,9 → 94,4 (ADR-0390).
- Prensa y Presidente: colectado y pendiente (punto 25).
- Lectura sistémica de octubre de Luis: publicada en el informe del mes.

### 28-oct
- Propuesta macro del 11-oct de Luis aplicada (punto 19). Carne puntúa el consumo de SAGyP
  (ADR-0392) · victimización rebaseada al 4T-2023 (ADR-0393); todas las demás bases usan oct-dic 2023.
- Auditoría indicador por indicador: pobreza fechada, piquetes con año cerrado, lectura = color
  (ADR-0394 a 0396).
- Bloque B de la auditoría, todo aplicado: transferencias no automáticas contra 2023 (ADR-0397)
  · producción legislativa sin leyes vetadas (ADR-0398) · rezago suma la demora de publicación
  (ADR-0399) · bloque del senador del día de la votación (ADR-0400, el error de datos del Senado)
  · cohesión sólo con votaciones divididas, anclas del bloque PRO (ADR-0401) · alineamiento de
  senadores contra la historia (ADR-0402) · resultado primario por desvíos de su historia
  (ADR-0403) · inversión, crédito privado y saldo comercial con cortes de la historia previa
  (ADR-0404; comercio, decidido sin cambios) · RIGI con la escala de las concesiones (ADR-0406) ·
  Corredores Viales fuera de privatizaciones, sin doble conteo (ADR-0407).
- Piquetes: ADR-0405 los pasó al país, ADR-0408 los devuelve a la Ciudad; el protocolo está
  vigente (la Cámara revocó la nulidad el 31-mar-2026, caso en la Corte Suprema sin fallo).
- Reservas netas a estabilidad monetaria, índice macro sin moverse (ADR-0409).
- Decretos de necesidad y urgencia por identificador del texto original (ADR-0410).
- Sin abreviaturas en el sitio (tanda 2, commit 597ec270) · rótulo de decretos por ley
  publicada · ficha de la brecha cambiaria revisada · dotación: el universo no cambió
  (sólo salieron INADI, 408 personas, y ENOHSA, 356: a lo sumo 0,3 de los 21,4 puntos) y la ficha
  lo dice.
- Votaciones: la corrección es que no son «divididas» en el código viejo (ahora sí, ADR-0401).
  RIGI provincial: rótulo corregido, la ficha aclara que no se superpone con el de gestión.
- Semáforo: el naranja pasa a `#FB8C00`. Páginas de cinturón con títulos en tres niveles (#84 a #88).

### 29-oct (commits 871ea1ff y d5ae41bc)
- Alquileres: «contratos vigentes» (INDEC) con nivel real contra el 4T-2023 (hoy ≈ el doble) y
  «avisos nuevos» (UdeSA – Mercado Libre) reconstruido contra el 4T-2023, 42 % más barato a
  sep-2026; la ficha declara la cadena (ADR-0411). Canastas descartadas.
- Padrón de ARCA fuera de la tarjeta y sin publicarse; se sigue bajando (ADR-0412).
- Informalidad: asalariados informales sin aportes propios, 30,0 % en 4T-2023 y 31,9 % en 2T-2026
  (ADR-0413). Resuelve la preocupación de Juan del 28-oct por los monotributistas contados como
  empleo precario.
- Gasto de funcionamiento: 12 meses contra todo 2023 (ADR-0414).
- Comercio, victimización y conflictividad: sin cambios (decisión de Juan).
- Ficha de mortalidad de pymes corregida (la serie del Observatorio de Empleo y Dinámica Empresarial no está congelada).
- Tanda 1 (commit 4767d976): piquetes a la Ciudad, reservas a estabilidad, decretos por identificador.
  Tanda 2 (597ec270): textos sin siglas. Cerrada la búsqueda de una serie de empleadores (ver ideas).

## Nota

Los documentos de WhatsApp anteriores a agosto (unos 60, de febrero a julio) no están
bajados en esta Mac: WhatsApp sólo guarda los que se abrieron. Son pedidos ya
incorporados (paramétricas, auditorías de julio, fichas de semáforo).
