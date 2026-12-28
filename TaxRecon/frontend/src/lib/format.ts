/* Money and date formatting for TaxRecon. Money is always integer paise
   (docs 02 §6.1); every monetary or period string in the UI is produced
   here, never inline in a component. */

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

export function formatPaise(paise: number): string {
  const sign = paise < 0 ? "-" : "";
  const abs = Math.abs(paise);
  const rupees = Math.trunc(abs / 100);
  const rest = abs % 100;
  return `${sign}₹${rupees.toLocaleString("en-IN")}.${String(rest).padStart(2, "0")}`;
}

export function formatPeriod(yyyymm: string): string {
  const year = yyyymm.slice(0, 4);
  const month = Number(yyyymm.slice(4, 6));
  const name = MONTHS[month - 1];
  if (!/^\d{4}$/.test(year) || name === undefined) {
    throw new RangeError(`not a YYYYMM period: ${yyyymm}`);
  }
  return `${name} ${year}`;
}
