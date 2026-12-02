import { type FieldErrors, type Loan, RISK_BANDS } from "./quote";

/** The form's values as typed. */
export type LoanInput = Record<keyof Loan, string>;

export type ParsedLoan = { loan: Loan } | { fieldErrors: FieldErrors };

// Digits with optional cents. Commas are allowed only where they separate thousands, so that
// "1,5" is refused and not read as 15.
const AMOUNT = /^\$?(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?$/;
const WHOLE_NUMBER = /^\d+$/;

/** Turns what was typed into a loan. This is for quick feedback; the backend has the final say. */
export function parseLoan(input: LoanInput): ParsedLoan {
  const amountText = input.loanAmount.trim();
  const termText = input.loanTermInMonths.trim();
  const loanAmount = AMOUNT.test(amountText) ? Number(amountText.replace(/[$,]/g, "")) : 0;
  const loanTermInMonths = WHOLE_NUMBER.test(termText) ? Number(termText) : 0;
  const riskBand = RISK_BANDS.find((band) => band === input.riskBand);

  const fieldErrors: FieldErrors = {};
  if (loanAmount <= 0) {
    fieldErrors.loanAmount = "Enter an amount above $0, such as 250,000 or 1500.50";
  }
  if (loanTermInMonths <= 0) {
    fieldErrors.loanTermInMonths = "Enter a whole number of months, 1 or more";
  }
  if (!riskBand) {
    fieldErrors.riskBand = "Choose a risk band";
  }

  if (!riskBand || Object.keys(fieldErrors).length > 0) return { fieldErrors };
  return { loan: { loanAmount, loanTermInMonths, riskBand } };
}
