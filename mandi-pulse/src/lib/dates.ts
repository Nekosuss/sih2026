import type { PeriodUnit } from "../types";

export function addPeriod(baseISO: string, offset: number, unit: PeriodUnit): Date {
  const d = new Date(baseISO);
  if (unit === "month") {
    d.setMonth(d.getMonth() + offset);
  } else {
    d.setDate(d.getDate() + offset);
  }
  return d;
}

export function formatShortDate(d: Date): string {
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}
