/** What the page works with, and what it needs from the backend. */

export const RISK_BANDS = ["LOW", "MEDIUM", "HIGH"] as const;
export type RiskBand = (typeof RISK_BANDS)[number];

export type Loan = {
  loanAmount: number;
  loanTermInMonths: number;
  riskBand: RiskBand;
};

export type Quote = {
  quoteId: string;
  /** A fraction of the loan amount: 0.015 is 1.5%. */
  commissionRate: number;
  totalCommission: number;
};

export type LoanField = keyof Loan;
export type FieldErrors = Partial<Record<LoanField, string>>;

export type QuoteOutcome =
  | { kind: "quoted"; quote: Quote }
  | { kind: "invalid"; message: string; fieldErrors: FieldErrors }
  | { kind: "failed"; message: string; requestId?: string };

/** Never rejects: every failure is an outcome the page can show. */
export type GenerateQuote = (loan: Loan) => Promise<QuoteOutcome>;
