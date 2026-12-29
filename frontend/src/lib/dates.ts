/**
 * Calendar-day helpers that work in the student's local time.
 *
 * A date-only string like "2026-12-28" must not go through `new Date(string)`,
 * which reads it as UTC midnight and shows the previous day west of Greenwich.
 */

export function parseDay(value: string): Date {
  const [y, m, d] = value.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function isoDay(day: Date): string {
  const m = String(day.getMonth() + 1).padStart(2, "0");
  const d = String(day.getDate()).padStart(2, "0");
  return `${day.getFullYear()}-${m}-${d}`;
}

export function addDays(day: Date, n: number): Date {
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() + n);
}

/** The Monday on or before ``day``. */
export function mondayOf(day: Date): Date {
  const offset = (day.getDay() + 6) % 7;
  return addDays(day, -offset);
}

export function weekLabel(monday: Date): string {
  return `Week of ${monday.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}`;
}

export function sameDay(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}
