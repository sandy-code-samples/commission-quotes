import { useState } from "react";

import { LoanForm } from "./LoanForm";
import type { FieldErrors, GenerateQuote, Loan, Quote } from "./quote";
import { QuoteResult } from "./QuoteResult";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "quoted"; loan: Loan; quote: Quote }
  | { kind: "failed"; message: string; requestId?: string };

type Props = { generateQuote: GenerateQuote };

export function QuotePage({ generateQuote }: Props) {
  const [state, setState] = useState<State>({ kind: "idle" });

  async function submit(loan: Loan): Promise<FieldErrors> {
    setState({ kind: "loading" });
    const outcome = await generateQuote(loan);
    switch (outcome.kind) {
      case "quoted":
        setState({ kind: "quoted", loan, quote: outcome.quote });
        return {};
      case "invalid":
        setState({ kind: "failed", message: outcome.message });
        return outcome.fieldErrors;
      case "failed":
        setState(outcome);
        return {};
    }
  }

  return (
    <main>
      <h1>Commission quote</h1>
      <div className="columns">
        <section className="card" aria-label="Loan details">
          <LoanForm isLoading={state.kind === "loading"} onSubmit={submit} />
        </section>

        <section className="card" aria-label="Quote">
          {/* Always present, so screen readers announce what appears in it. */}
          <div role="status">
            {state.kind === "idle" && <p>Enter the loan details to get a quote.</p>}
            {state.kind === "loading" && <p className="loading">Generating your quote…</p>}
            {state.kind === "quoted" && <QuoteResult loan={state.loan} quote={state.quote} />}
          </div>
          {state.kind === "failed" && (
            <div role="alert" className="failure">
              <h2>We could not get a quote</h2>
              <p>{state.message}</p>
              {state.requestId && (
                <p className="id">If it keeps happening, report it with this reference: {state.requestId}</p>
              )}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
