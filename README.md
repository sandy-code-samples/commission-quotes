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
