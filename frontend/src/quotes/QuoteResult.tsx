import { formatMoney, formatRate, formatTerm, RISK_BAND_LABELS } from "./format";
import type { Loan, Quote } from "./quote";

type Props = { loan: Loan; quote: Quote };

/** Shows the loan with its quote, because the form may have been edited since. */
export function QuoteResult({ loan, quote }: Props) {
  return (
    <>
      <h2>Your quote</h2>
      <p>
        {formatMoney(loan.loanAmount)} over {formatTerm(loan.loanTermInMonths)},{" "}
        {RISK_BAND_LABELS[loan.riskBand].toLowerCase()} risk
      </p>
      <dl>
        <dt>Total commission</dt>
        <dd className="total">{formatMoney(quote.totalCommission)}</dd>
        <dt>Commission rate</dt>
        <dd>{formatRate(quote.commissionRate)}</dd>
        <dt>Quote ID</dt>
        <dd className="id">{quote.quoteId}</dd>
      </dl>
    </>
  );
}
