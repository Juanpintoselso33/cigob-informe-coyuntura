// Genera «261218_propuesta_postura_campo.docx»: propuesta para la reunión con Luis Babino y Diego Dequino sobre cómo
// se promedian las cámaras en apoyo_campo (ADR-0384). Estilo de los entregables de CiGob (Arial, verde, logo).
// Uso: NODE_PATH=<carpeta con docx@9>/node_modules node generar.cjs <carpeta de salida>
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, AlignmentType,
  BorderStyle, ShadingType, Header, Footer, ImageRun, PageNumber, LevelFormat, VerticalAlign,
} = require("docx");

const SALIDA = path.join(process.argv[2] || __dirname, "261218_propuesta_postura_campo.docx");
const LOGO = path.join(__dirname, "logo-cigob.png");
const VERDE = "1F3A34", TEXTO = "333333", GRIS = "5F6360", FONDO = "F6F8F7", BORDE = "D5DAD8";

const run = (text, o = {}) => new TextRun({ text, color: TEXTO, size: 21, ...o });
const b = (text) => run(text, { bold: true });
function p(partes, o = {}) {
  const hijos = (Array.isArray(partes) ? partes : [partes]).map((x) => (typeof x === "string" ? run(x) : x));
  return new Paragraph({ children: hijos, spacing: { after: 200, line: 320 }, ...o });
}
const titulo = (text) => new Paragraph({
  children: [new TextRun({ text, bold: true, color: VERDE, size: 28 })],
  border: { bottom: { style: BorderStyle.SINGLE, color: VERDE, size: 6, space: 4 } },
  spacing: { before: 420, after: 220 }, keepNext: true,
});
const item = (partes) => p(partes, { numbering: { reference: "vinetas", level: 0 }, spacing: { after: 120, line: 300 } });
const numerado = (partes) => p(partes, { numbering: { reference: "opciones", level: 0 }, spacing: { after: 160, line: 310 } });
const aire = () => new Paragraph({ children: [], spacing: { after: 120 } });

const borde = { style: BorderStyle.SINGLE, size: 4, color: BORDE };
const bordes = { top: borde, bottom: borde, left: borde, right: borde };
function tabla(anchos, encabezado, filas, alinear = [], resaltar = -1) {
  const celda = (txt, i, enc, par, seguir, negrita) => new TableCell({
    width: { size: anchos[i], type: WidthType.DXA },
    borders: bordes,
    verticalAlign: VerticalAlign.CENTER,
    shading: { type: ShadingType.CLEAR, color: "auto", fill: enc ? VERDE : par ? FONDO : "FFFFFF" },
    margins: { top: 60, bottom: 60, left: 90, right: 90 },
    children: [new Paragraph({
      keepNext: seguir,
      alignment: alinear[i] || AlignmentType.LEFT,
      children: [new TextRun({ text: String(txt), size: 18, bold: enc || negrita, color: enc ? "FFFFFF" : TEXTO })],
    })],
  });
  return new Table({
    width: { size: anchos.reduce((a, x) => a + x, 0), type: WidthType.DXA },
    columnWidths: anchos,
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: encabezado.map((t, i) => celda(t, i, true, false, true, false)) }),
      ...filas.map((f, j) => new TableRow({ cantSplit: true, children: f.map((t, i) => celda(t, i, false, j % 2 === 1, j < filas.length - 1, j === resaltar)) })),
    ],
  });
}
const R = AlignmentType.RIGHT;
const n = (x) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(2).replace(".", ",");

const SERIE = [["2026-01", -0.54, -0.63, -0.54, -0.39], ["2026-02", -0.47, -0.55, -0.47, -0.34], ["2026-03", -0.45, -0.53, -0.45, -0.33], ["2026-04", -0.43, -0.52, -0.43, -0.31], ["2026-05", -0.26, -0.46, -0.26, -0.22], ["2026-06", -0.14, -0.44, -0.14, -0.14], ["2026-07", -0.12, -0.45, -0.12, -0.12], ["2026-08", -0.18, -0.51, -0.18, -0.17], ["2026-09", -0.15, -0.52, -0.15, -0.16], ["2026-10", -0.15, -0.50, -0.15, -0.15], ["2026-11", -0.16, -0.53, -0.16, -0.16], ["2026-12", -0.01, -0.60, -0.52, -0.13]];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

const cuerpo = [];
cuerpo.push(p("El indicador de postura del campo es el saldo de lo que Coninagro, la SRA y la CRA dicen del Gobierno nacional en los últimos doce meses: de −1 (todo crítica) a +1 (todo apoyo). Desde el ADR-0384, a propuesta de Luis, es el promedio simple de las tres cámaras: cada entidad vale lo mismo, publique mucho o poco."));
cuerpo.push(p("En diciembre el saldo saltó de −0,16 a −0,01 sin que ninguna cámara cambiara de postura. Traigo qué lo movió y una propuesta para que no vuelva a pasar, sin abandonar el principio de que cada entidad vale lo mismo. No cambié nada en el Monitor: decide la reunión."));

cuerpo.push(titulo("Qué hay que decidir"));
cuerpo.push(p([b("Cómo se promedian las cámaras cuando una tiene muy pocos pronunciamientos. "), "Propongo la regla D de abajo: cada cámara sigue valiendo lo mismo, pero su saldo se acerca a cero cuando habla poco. Mantiene el «promediando entidades» de Luis y es la regla con los saltos más chicos."]));

cuerpo.push(titulo("Qué pasó en diciembre"));
cuerpo.push(p("La ventana de diciembre va de enero a diciembre de 2026. Al correrse un mes salieron cuatro comunicados de la SRA de diciembre de 2025: dos críticas al Gobierno nacional (3 y 9 de diciembre) y dos apoyos. A la SRA le quedaron cuatro pronunciamientos en el año, los cuatro de apoyo, y su saldo pasó de +0,50 a +1,00."));
cuerpo.push(tabla([2600, 2300, 2300, 2438], ["Cámara", "Noviembre (apoyos / críticas)", "Diciembre (apoyos / críticas)", "Saldo nov. → dic."], [
  ["Coninagro", "2 / 3", "2 / 3", "−0,20 → −0,20"],
  ["CRA", "4 / 34", "3 / 33", "−0,79 → −0,83"],
  ["SRA", "6 / 2", "4 / 0", "+0,50 → +1,00"],
  ["Promedio de las tres", "", "", "−0,16 → −0,01"],
], [0, R, R, R], 3));
cuerpo.push(aire());
cuerpo.push(p("Esos cuatro comunicados de la SRA pesan lo mismo que los 36 de la CRA. Con tan pocos casos, un comunicado que entra o sale de la ventana mueve un tercio del indicador. El puntaje de la card pasó de 54,8 a 64,3."));

cuerpo.push(titulo("Las cuatro reglas, mes a mes"));
cuerpo.push(numerado([b("A. Como está hoy: "), "promedio simple de las cámaras con al menos tres pronunciamientos."]));
cuerpo.push(numerado([b("B. Todas las notas juntas: "), "(apoyos − críticas) / total, sumando las tres cámaras. Es la cuenta de la industria y el comercio."]));
cuerpo.push(numerado([b("C. Promedio simple con un mínimo de cinco: "), "como hoy, pero una cámara necesita cinco pronunciamientos para entrar."]));
cuerpo.push(numerado([b("D. Promedio simple con saldo prudente: "), "cada cámara vale lo mismo, pero su saldo se calcula como (apoyos − críticas) / (apoyos + críticas + 5). Es como sumarle a cada una cinco pronunciamientos neutros: con muchos casos casi no cambia nada; con pocos, el saldo se acerca a cero."]));
cuerpo.push(tabla([2238, 1850, 1850, 1850, 1850], ["Mes (12 meses móviles)", "A. Hoy", "B. Todas juntas", "C. Mínimo 5", "D. Prudente"],
  SERIE.map(([m, a, bb, c, d]) => [`${MESES[+m.slice(5) - 1]} de ${m.slice(0, 4)}`, n(a), n(bb), n(c), n(d)]),
  [0, R, R, R, R], 11));
cuerpo.push(aire());
cuerpo.push(p("La serie empieza en enero de 2026: antes no hay archivo completo de las tres cámaras. Cálculo sobre los 771 comunicados codificados al 18 de diciembre."));

cuerpo.push(titulo("Cómo se comporta cada una"));
cuerpo.push(tabla([2300, 1700, 5638], ["Regla", "Salto mayor de un mes", "Lectura"], [
  ["A. Hoy", "0,17", "Respeta a las entidades, pero una cámara con cuatro comunicados mueve un tercio del indicador (diciembre)."],
  ["B. Todas juntas", "0,09", "Estable, pero la CRA aporta 36 de los 45 pronunciamientos y decide sola. Es la que el ADR-0384 descartó por eso. Diciembre: −0,60, en rojo."],
  ["C. Mínimo 5", "0,35", "Corrige diciembre sacando a la SRA, pero el indicador salta cada vez que una cámara cruza el mínimo. Diciembre: −0,52."],
  ["D. Prudente", "0,09", "Respeta a las entidades y es la más estable. Igual que hoy entre junio y noviembre; en diciembre −0,13 en vez de −0,01."],
], [0, R, 0], 3));
cuerpo.push(aire());
cuerpo.push(p([b("Contra mi propuesta: "), "el número 5 es una elección. Con 3 se parece más a la regla de hoy y con 10 se acerca a cero en todos los meses. Lo elegí porque es chico frente a los 36 pronunciamientos de la CRA y grande frente a una cámara que habló cuatro veces en el año. Además, D modera los primeros meses del año (−0,39 en vez de −0,54 en enero), cuando la SRA y Coninagro tenían pocos pronunciamientos."]));

cuerpo.push(titulo("Dos datos más del colector"));
cuerpo.push(item([b("SRA: "), "su sitio bloquea los pedidos que salen de los servidores de GitHub, donde corre el Monitor cada noche. Desde el 9 de noviembre publicó cinco comunicados que no se leyeron. El único crítico apunta a la Provincia de Buenos Aires, así que no habría cambiado el saldo. Se arregla leyéndolos desde una computadora de CiGob."]));
cuerpo.push(item([b("CRA: "), "no publica nada desde el 26 de octubre. Es real, no un error del colector: su página de prensa termina ahí."]));

const logo = fs.readFileSync(LOGO);
const doc = new Document({
  styles: { default: { document: { run: { font: "Arial", size: 21, color: TEXTO } } } },
  numbering: { config: [
    { reference: "vinetas", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
    { reference: "opciones", levels: [{ level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1600, right: 1134, bottom: 1134, left: 1134, header: 567 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new ImageRun({ type: "png", data: logo, transformation: { width: 126, height: 38 } })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
      new TextRun({ text: "Fundación CiGob   ·   página ", color: GRIS, size: 16 }),
      new TextRun({ children: [PageNumber.CURRENT], color: GRIS, size: 16 }),
      new TextRun({ text: " de ", color: GRIS, size: 16 }),
      new TextRun({ children: [PageNumber.TOTAL_PAGES], color: GRIS, size: 16 }),
    ] })] }) },
    children: [
      new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: "CIGOB · MONITOR DEL PLAN DE GOBIERNO", color: GRIS, size: 17, characterSpacing: 60 })] }),
      new Paragraph({ spacing: { after: 100 }, children: [new TextRun({ text: "Postura del campo: cómo se promedian las cámaras", bold: true, color: VERDE, size: 40 })] }),
      new Paragraph({ spacing: { after: 240 }, children: [new TextRun({ text: "Para la reunión con Luis Babino y Diego Dequino · Juan Pintos Elso · 18 de diciembre de 2026", color: GRIS, size: 21 })] }),
      ...cuerpo,
    ],
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(SALIDA, buf); console.log(SALIDA); });
