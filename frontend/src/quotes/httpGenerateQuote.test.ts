import { afterEach, describe, expect, it, vi } from "vitest";

import { httpGenerateQuote } from "./httpGenerateQuote";
import type { Loan } from "./quote";

const LOAN: Loan = { loanAmount: 250000, loanTermInMonths: 48, riskBand: "MEDIUM" };
const QUOTE = { quoteId: "quote-1", commissionRate: 0.015, totalCommission: 3750 };

function backendResponds(status: number, body: string) {
  const fetch = vi.fn<typeof globalThis.fetch>(async () => new Response(body, { status }));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

afterEach(() => vi.unstubAllGlobals());

describe("httpGenerateQuote", () => {
  it("sends the loan and returns the quote", async () => {
    const fetch = backendResponds(200, JSON.stringify(QUOTE));

    expect(await httpGenerateQuote(LOAN)).toEqual({ kind: "quoted", quote: QUOTE });

    expect(fetch).toHaveBeenCalledOnce();
    const [url, init] = fetch.mock.calls[0] ?? [];
    expect(url).toBe("/api/quotes");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(LOAN);
  });

  it("returns the backend's problems with each field", async () => {
    const body = {
      error: "InvalidLoan",
      message: "Check the loan details and try again.",
      fields: [{ field: "loanAmount", message: "Must be more than $0" }],
      requestId: null,
    };
    backendResponds(422, JSON.stringify(body));

    expect(await httpGenerateQuote(LOAN)).toEqual({
      kind: "invalid",
      message: body.message,
      fieldErrors: { loanAmount: "Must be more than $0" },
    });
  });

  it.each([502, 504])("returns the message and request ID from a %d", async (status) => {
    const body = { error: "Any", message: "Please try again.", fields: [], requestId: "abc" };
    backendResponds(status, JSON.stringify(body));

    expect(await httpGenerateQuote(LOAN)).toEqual({
      kind: "failed",
      message: "Please try again.",
      requestId: "abc",
    });
  });

  it.each([
    [500, ""],
    [502, "<html>Bad gateway</html>"],
    [404, '{"detail":"Not Found"}'],
    [200, "{}"],
    [200, "not json"],
  ])("handles an unexpected %d response: %j", async (status, body) => {
    backendResponds(status, body);

    expect(await httpGenerateQuote(LOAN)).toEqual({
      kind: "failed",
      message: "Something went wrong. Please try again.",
    });
  });

  it("says so when the server cannot be reached", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));

    expect(await httpGenerateQuote(LOAN)).toMatchObject({
      kind: "failed",
      message: expect.stringContaining("Could not reach the server"),
    });
  });
});
