import { describe, expect, it } from "vitest";

import { parseLoan } from "./parseLoan";

const VALID = { loanAmount: "250000", loanTermInMonths: "48", riskBand: "MEDIUM" };

describe("parseLoan", () => {
  it("turns valid input into a loan", () => {
    expect(parseLoan(VALID)).toEqual({
      loan: { loanAmount: 250000, loanTermInMonths: 48, riskBand: "MEDIUM" },
    });
  });

  it.each([
    ["250,000", 250000],
    ["$1,250,000.50", 1250000.5],
    [" 1500.5 ", 1500.5],
    ["0.01", 0.01],
  ])("reads the amount %j as %d", (loanAmount, expected) => {
    expect(parseLoan({ ...VALID, loanAmount })).toMatchObject({ loan: { loanAmount: expected } });
  });

  it.each(["", "0", "-5", "lots", "1,5", "25,00", "1.005", "1e5", "Infinity", "NaN"])(
    "refuses the amount %j",
    (loanAmount) => {
      expect(parseLoan({ ...VALID, loanAmount })).toEqual({
        fieldErrors: { loanAmount: expect.any(String) },
      });
    },
  );

  it.each(["", "0", "-12", "12.5", "a year"])("refuses the term %j", (loanTermInMonths) => {
    expect(parseLoan({ ...VALID, loanTermInMonths })).toEqual({
      fieldErrors: { loanTermInMonths: expect.any(String) },
    });
  });

  it("reports every problem at once", () => {
    const result = parseLoan({ loanAmount: "", loanTermInMonths: "", riskBand: "" });

    expect(result).toEqual({
      fieldErrors: {
        loanAmount: expect.any(String),
        loanTermInMonths: expect.any(String),
        riskBand: expect.any(String),
      },
    });
  });
});
