import type { FieldErrors, GenerateQuote, LoanField, Quote, QuoteOutcome } from "./quote";

/** Longer than the backend waits for the vendor, so this only ends a request that is stuck. */
const TIMEOUT_MS = 30_000;

const UNEXPECTED: QuoteOutcome = {
  kind: "failed",
  message: "Something went wrong. Please try again.",
};

type ErrorBody = {
  message: string;
  fields: { field: string; message: string }[];
  requestId: string | null;
};

/** Gets a quote from our backend, which holds the vendor's API key. */
export const httpGenerateQuote: GenerateQuote = async (loan) => {
  let response: Response;
  try {
    response = await fetch("/api/quotes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(loan),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    return {
      kind: "failed",
      message: "Could not reach the server. Check your connection and try again.",
    };
  }

  // A proxy in front of the backend can respond with something that is not JSON.
  const body: unknown = await response.json().catch(() => null);

  if (response.ok) return isQuote(body) ? { kind: "quoted", quote: body } : UNEXPECTED;
  if (!isErrorBody(body)) return UNEXPECTED;
  if (response.status === 422) {
    return { kind: "invalid", message: body.message, fieldErrors: toFieldErrors(body) };
  }
  return { kind: "failed", message: body.message, requestId: body.requestId ?? undefined };
};

function toFieldErrors(body: ErrorBody): FieldErrors {
  const errors: FieldErrors = {};
  for (const { field, message } of body.fields) errors[field as LoanField] ??= message;
  return errors;
}

function isQuote(body: unknown): body is Quote {
  return (
    isObject(body) &&
    typeof body.quoteId === "string" &&
    typeof body.commissionRate === "number" &&
    typeof body.totalCommission === "number"
  );
}

function isErrorBody(body: unknown): body is ErrorBody {
  return isObject(body) && typeof body.message === "string" && Array.isArray(body.fields);
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
