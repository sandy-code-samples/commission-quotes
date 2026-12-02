import { type ReactNode, type SubmitEvent, useState } from "react";
import { flushSync } from "react-dom";

import { RISK_BAND_LABELS } from "./format";
import { type LoanInput, parseLoan } from "./parseLoan";
import { type FieldErrors, type Loan, type LoanField, RISK_BANDS } from "./quote";

type Props = {
  isLoading: boolean;
  /** Called with a loan that looks valid. Resolves to any problems the backend found with it. */
  onSubmit: (loan: Loan) => Promise<FieldErrors>;
};

export function LoanForm({ isLoading, onSubmit }: Props) {
  const [input, setInput] = useState<LoanInput>({
    loanAmount: "",
    loanTermInMonths: "",
    riskBand: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});

  function change(field: LoanField, value: string) {
    setInput((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;

    const parsed = parseLoan(input);
    const found = "loan" in parsed ? await onSubmit(parsed.loan) : parsed.fieldErrors;

    // Render the messages first, so a screen reader reads them when the field gets focus.
    flushSync(() => setErrors(found));
    form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }

  /** What every field's input has in common. */
  function inputProps(field: LoanField) {
    return {
      id: field,
      name: field,
      value: input[field],
      onChange: (event: { target: { value: string } }) => change(field, event.target.value),
      "aria-invalid": errors[field] !== undefined,
      "aria-describedby": errors[field] ? errorId(field) : undefined,
    };
  }

  return (
    <form onSubmit={submit} noValidate>
      <Field field="loanAmount" label="Loan amount ($)" error={errors.loanAmount}>
        <input type="text" inputMode="decimal" autoComplete="off" {...inputProps("loanAmount")} />
      </Field>

      <Field
        field="loanTermInMonths"
        label="Loan term (months)"
        error={errors.loanTermInMonths}
      >
        <input
          type="text"
          inputMode="numeric"
          autoComplete="off"
          {...inputProps("loanTermInMonths")}
        />
      </Field>

      <Field field="riskBand" label="Risk band" error={errors.riskBand}>
        <select {...inputProps("riskBand")}>
          <option value="">Choose a risk band</option>
          {RISK_BANDS.map((band) => (
            <option key={band} value={band}>
              {RISK_BAND_LABELS[band]}
            </option>
          ))}
        </select>
      </Field>

      <button type="submit" disabled={isLoading}>
        {isLoading ? "Generating…" : "Generate Quote"}
      </button>
    </form>
  );
}

type FieldProps = { field: LoanField; label: string; error?: string; children: ReactNode };

function Field({ field, label, error, children }: FieldProps) {
  return (
    <div className="field">
      <label htmlFor={field}>{label}</label>
      {children}
      {error && (
        <p className="field-error" id={errorId(field)}>
          {error}
        </p>
      )}
    </div>
  );
}

function errorId(field: LoanField): string {
  return `${field}-error`;
}
