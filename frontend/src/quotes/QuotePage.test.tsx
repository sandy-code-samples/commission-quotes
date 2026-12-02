import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { GenerateQuote, Loan, QuoteOutcome } from "./quote";
import { QuotePage } from "./QuotePage";

const QUOTED: QuoteOutcome = {
  kind: "quoted",
  quote: { quoteId: "quote-1", commissionRate: 0.0125, totalCommission: 3125.5 },
};
const FAILED: QuoteOutcome = { kind: "failed", message: "Please try again.", requestId: "abc" };

/** Remembers the loans it is asked about, and answers only when told to. */
function fakeBackend() {
  const loans: Loan[] = [];
  let answer: (outcome: QuoteOutcome) => void = () => {};
  const generateQuote: GenerateQuote = (loan) => {
    loans.push(loan);
    return new Promise((resolve) => {
      answer = resolve;
    });
  };
  return { generateQuote, loans, answer: (outcome: QuoteOutcome) => answer(outcome) };
}

function setUp() {
  const backend = fakeBackend();
  render(<QuotePage generateQuote={backend.generateQuote} />);
  return { backend, user: userEvent.setup() };
}

const amount = () => screen.getByLabelText(/loan amount/i);
const term = () => screen.getByLabelText(/loan term/i);
const riskBand = () => screen.getByLabelText(/risk band/i);
const button = () => screen.getByRole("button");

async function submitLoan(user: ReturnType<typeof userEvent.setup>) {
  await user.type(amount(), "250,000");
  await user.type(term(), "72");
  await user.selectOptions(riskBand(), "Low");
  await user.click(button());
}

describe("QuotePage", () => {
  it("shows the quote for the loan that was entered", async () => {
    const { backend, user } = setUp();

    await submitLoan(user);
    backend.answer(QUOTED);

    expect(await screen.findByText("$3,125.50")).toBeVisible();
    expect(screen.getByText("1.25%")).toBeVisible();
    expect(screen.getByText("quote-1")).toBeVisible();
    expect(screen.getByText("$250,000.00 over 72 months, low risk")).toBeVisible();
    expect(backend.loans).toEqual([
      { loanAmount: 250000, loanTermInMonths: 72, riskBand: "LOW" },
    ]);
  });

  it("shows that it is loading and cannot be submitted twice", async () => {
    const { backend, user } = setUp();

    await submitLoan(user);

    expect(screen.getByRole("status")).toHaveTextContent("Generating your quote");
    expect(button()).toBeDisabled();
    await user.click(button());
    await user.type(amount(), "{Enter}");
    expect(backend.loans).toHaveLength(1);

    backend.answer(QUOTED);
    expect(await screen.findByRole("button", { name: "Generate Quote" })).toBeEnabled();
  });

  it("shows a failure, keeps what was typed and can be tried again", async () => {
    const { backend, user } = setUp();

    await submitLoan(user);
    backend.answer(FAILED);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Please try again.");
    expect(alert).toHaveTextContent("abc");
    expect(amount()).toHaveValue("250,000");

    await user.click(button());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    backend.answer(QUOTED);
    expect(await screen.findByText("$3,125.50")).toBeVisible();
  });

  it("removes the old quote when a new one is requested", async () => {
    const { backend, user } = setUp();
    await submitLoan(user);
    backend.answer(QUOTED);
    await screen.findByText("$3,125.50");

    await user.click(button());

    expect(screen.queryByText("$3,125.50")).not.toBeInTheDocument();
  });

  it("explains invalid input without calling the backend", async () => {
    const { backend, user } = setUp();

    await user.type(amount(), "-5");
    await user.type(term(), "12");
    await user.click(button());

    expect(amount()).toBeInvalid();
    expect(amount()).toHaveAccessibleDescription(/above \$0/);
    expect(amount()).toHaveFocus();
    expect(term()).toBeValid();
    expect(riskBand()).toHaveAccessibleDescription("Choose a risk band");
    expect(backend.loans).toEqual([]);

    await user.type(amount(), "0");
    expect(amount()).toBeValid();
    expect(amount()).toHaveFocus();
  });

  it("shows the backend's problem next to its field", async () => {
    const { backend, user } = setUp();

    await submitLoan(user);
    backend.answer({
      kind: "invalid",
      message: "Check the loan details and try again.",
      fieldErrors: { loanTermInMonths: "Too long" },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent("Check the loan details");
    expect(term()).toHaveAccessibleDescription("Too long");
    expect(term()).toHaveFocus();
  });
});
