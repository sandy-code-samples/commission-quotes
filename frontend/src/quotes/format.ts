import type { RiskBand } from "./quote";

export const RISK_BAND_LABELS: Record<RiskBand, string> = {
  LOW: "Low",
  MEDIUM: "Medium",
  HIGH: "High",
};

const money = new Intl.NumberFormat("en-AU", { style: "currency", currency: "AUD" });
const percent = new Intl.NumberFormat("en-AU", { style: "percent", maximumFractionDigits: 4 });

export function formatMoney(amount: number): string {
  return money.format(amount);
}

/** Formats a fraction as a percentage: 0.0125 is 1.25%. */
export function formatRate(rate: number): string {
  return percent.format(rate);
}

export function formatTerm(months: number): string {
  return months === 1 ? "1 month" : `${months} months`;
}
