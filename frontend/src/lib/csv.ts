/**
 * CSV for students' own data: from Excel, Google Sheets, Numbers or a data
 * logger. Handles quoted cells, commas inside quotes, Windows line endings, a
 * byte-order mark, and semicolon- or tab-separated files.
 */

export interface ParsedTable {
  columns: string[];
  rows: string[][];
  /** Plain-language notes about anything that was fixed up while reading. */
  notes: string[];
}

export const MAX_ROWS = 2000;
export const MAX_COLUMNS = 20;
export const MAX_FILE_BYTES = 1_000_000;

function detectDelimiter(text: string): string {
  const sample = text.split(/\r?\n/).slice(0, 10).join("\n");
  const counts = [",", ";", "\t"].map((d) => [d, sample.split(d).length - 1] as const);
  counts.sort((a, b) => b[1] - a[1]);
  return counts[0][1] > 0 ? counts[0][0] : ",";
}

function splitRecords(text: string, delimiter: string): string[][] {
  const records: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          cell += '"';
          i++;
        } else {
          quoted = false;
        }
      } else {
        cell += ch;
      }
    } else if (ch === '"' && cell.trim() === "") {
      quoted = true;
      cell = "";
    } else if (ch === delimiter) {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell);
      records.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }
  if (cell !== "" || row.length) {
    row.push(cell);
    records.push(row);
  }
  return records;
}

export function parseCsv(input: string): ParsedTable {
  const text = input.replace(/^\uFEFF/, "");
  const delimiter = detectDelimiter(text);
  const records = splitRecords(text, delimiter)
    .map((r) => r.map((c) => c.trim()))
    .filter((r) => r.some((c) => c !== ""));
  if (records.length < 2) {
    throw new Error("The file needs a header row and at least one row of data.");
  }
  const notes: string[] = [];
  let header = records[0];
  // A spreadsheet often leaves trailing empty columns.
  let width = header.length;
  while (width > 0 && header[width - 1] === "" && records.every((r) => (r[width - 1] ?? "") === "")) width--;
  if (width < 2) throw new Error("A graph needs at least two columns: one for the x-axis and one to plot.");
  if (width > MAX_COLUMNS) {
    notes.push(`Only the first ${MAX_COLUMNS} of ${width} columns were kept.`);
    width = MAX_COLUMNS;
  }
  header = header.slice(0, width).map((h, i) => h || `Column ${i + 1}`);

  let body = records.slice(1);
  if (body.length > MAX_ROWS) {
    notes.push(`Only the first ${MAX_ROWS} of ${body.length} rows were kept.`);
    body = body.slice(0, MAX_ROWS);
  }
  let ragged = 0;
  const rows = body.map((r) => {
    if (r.length !== width && !(r.length > width && r.slice(width).every((c) => c === ""))) ragged++;
    const out = r.slice(0, width).map((c) => c.slice(0, 100));
    while (out.length < width) out.push("");
    return out;
  });
  if (ragged) {
    notes.push(
      `${ragged} row${ragged === 1 ? " had" : "s had"} a different number of cells from the header. Missing cells were left blank; check the table below.`,
    );
  }
  return { columns: header, rows, notes };
}

const NUMBER = /^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$/;
const THOUSANDS = /^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$/;

/** The same rule as the server: plain numbers, thousands commas and a trailing % are numbers. */
export function asNumber(cell: string | null | undefined): number | null {
  if (cell == null) return null;
  let value = cell.trim().replace(/%$/, "").trim();
  if (THOUSANDS.test(value)) value = value.replace(/,/g, "");
  if (!NUMBER.test(value)) return null;
  return Number(value);
}

export function numericShare(rows: string[][], column: number): number {
  const filled = rows.filter((r) => (r[column] ?? "") !== "");
  if (!filled.length) return 0;
  return filled.filter((r) => asNumber(r[column]) !== null).length / filled.length;
}
