# Commission quotes

Staff enter loan details and get a commission quote from a third-party vendor. The vendor's API is not available yet, so this repository includes a mock of it.

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.14 if it is missing.

## Mock vendor API

```sh
cd mock-vendor
cp .env.example .env
uv run --env-file .env uvicorn mock_vendor.main:create_app --factory --port 8001
```

```sh
curl -X POST localhost:8001/commission-quotes \
  -H 'api-key: local-dev-key' -H 'Content-Type: application/json' \
  -d '{"loanAmount": 250000, "loanTermInMonths": 48, "riskBand": "MEDIUM"}'
```

With the settings in `.env.example`, about 20% of valid requests return a 503 and 10% take 10 seconds. Change `ERROR_RATE`, `SLOW_RATE` and `SLOW_SECONDS` in `.env` to see a particular case.

The agreed contract does not cover these points, so they are assumptions:

- The path is `POST /commission-quotes`.
- `commissionRate` is a fraction of the loan amount: `0.015` is 1.5%.
- The rates themselves are made up.

Run the checks from `mock-vendor/`:

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

## Backend

The only part that talks to the vendor, so the API key stays on the server. Start the mock vendor first, then in another terminal:

```sh
cd backend
cp .env.example .env
uv run --env-file .env uvicorn main:create_app --factory --app-dir src --port 8000
```

```sh
curl -X POST localhost:8000/api/quotes -H 'Content-Type: application/json' \
  -d '{"loanAmount": 250000, "loanTermInMonths": 48, "riskBand": "MEDIUM"}'
```

Interactive API docs are at http://localhost:8000/docs.

| What happens | Response |
|---|---|
| Loan details are invalid | 422, naming each field |
| The vendor takes longer than `VENDOR_TIMEOUT_SECONDS` | 504 |
| The vendor fails, is unreachable, refuses our API key or breaks the contract | 502 |

Every 5xx has a `requestId` that finds the cause in the backend's log. The cause itself is not sent to the browser.

Requests to the vendor are not retried. The contract has no idempotency key, so retrying one that timed out could create a second quote. The user decides whether to try again.

A loan needs an amount above $0 with at most two decimal places, and a term of at least one whole month. The brief gives no lending limits, so none are enforced.

Run the checks from `backend/`. The end-to-end tests start the mock vendor themselves.

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run lint-imports      # fails if the domain or application imports an adapter or technology
```
