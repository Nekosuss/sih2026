import type { CommodityData } from "../types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

export interface TickerEntry {
  key: string;
  label: string;
  unit: string;
  price: number;
  deltaPct: number;
  up: boolean;
  risk: number;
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

export function fetchForecast(key: string, horizon?: number): Promise<CommodityData> {
  const query = horizon != null ? `?horizon=${horizon}` : "";
  return getJson<CommodityData>(`/api/commodities/${key}/forecast${query}`);
}

export function fetchTicker(): Promise<TickerEntry[]> {
  return getJson<TickerEntry[]>("/api/ticker");
}

export function fetchCommodities(): Promise<CommodityMeta[]> {
  return getJson<CommodityMeta[]>("/api/commodities");
}

export async function fetchAdvisoryPdf(key: string): Promise<Blob> {
  const res = await fetch(`${BASE_URL}/api/commodities/${key}/advisory.pdf`);
  if (!res.ok) {
    throw new Error(`Advisory PDF request failed: ${res.status}`);
  }
  return res.blob();
}
