export type FactorDirection = "pos" | "neg";

export interface Factor {
  name: string;
  desc: string;
  val: number;
  dir: FactorDirection;
}

export type PeriodUnit = "day" | "month";

export interface CommodityData {
  key: string;
  label: string;
  unit: string;
  model: string;
  /** What each step in `hist`/`forecast` represents. Defaults to "day" if absent. */
  periodUnit?: PeriodUnit;
  /** ISO date (YYYY-MM-DD) of the last known/"today" price — the anchor `hist`/`forecast` share. */
  asOfDate?: string;
  /** Real backtest MAPE, only present for models with an actual backtest (not mock commodities). */
  backtestMape?: number;
  hist: number[];
  forecast: number[];
  /** ARIMA's forward forecast over the same horizon, for the "vs. the Dept.'s current method" overlay. Real models only. */
  arimaForecast?: number[];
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
