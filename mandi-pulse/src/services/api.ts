import type { CommodityData } from "../types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

export interface TickerEntry {
  key: string;
  label: string;
  unit: string;
  price: number;
  deltaPct: number;
  up: boolean;
}

export interface CommodityMeta {
  key: string;
  label: string;
  unit: string;
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`);
  if (!res.ok) {
    throw new Error(`Request to ${path} failed: ${res.status}`);
  }
  return res.json();
}

export function fetchForecast(key: string, days = 21): Promise<CommodityData> {
  return getJson<CommodityData>(`/api/commodities/${key}/forecast?days=${days}`);
}

export function fetchTicker(): Promise<TickerEntry[]> {
  return getJson<TickerEntry[]>("/api/ticker");
}

export function fetchCommodities(): Promise<CommodityMeta[]> {
  return getJson<CommodityMeta[]>("/api/commodities");
}
