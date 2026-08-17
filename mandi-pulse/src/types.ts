export type FactorDirection = "pos" | "neg";

export interface Factor {
  name: string;
  desc: string;
  val: number;
  dir: FactorDirection;
}

export interface CommodityData {
  key: string;
  label: string;
  unit: string;
  model: string;
  hist: number[];
  forecast: number[];
  band: number;
  spikePct: number;
  risk: number;
  riskLabel: string;
  /** Contains trusted inline markup (e.g. `<strong>`) for the headline emphasis. */
  alertHeadline: string;
  alertBody: string;
  memoBody: string;
  memoQty: string;
  memoWindow: string;
  factors: Factor[];
}
