# Commission quotes

Staff enter loan details and get a commission quote from a third-party vendor. The vendor's API is not available yet, so this repository includes a mock of it.

```
Browser (React)  →  Backend (FastAPI)  →  Mock vendor API (FastAPI)
                    holds the API key     requires the api-key header, fails at random
```

## Run it

### With Docker

```sh
docker compose up --build
```

Open http://localhost:5173. Submit the form a few times: about 4% of requests fail and 12% time out after 5 seconds, because the mock vendor is unreliable on purpose. The mock returns an error for 20% of requests, but the backend retries those once.

To see one case every time:

```sh
ERROR_RATE=0 SLOW_RATE=0 docker compose up     # always succeeds
ERROR_RATE=1 SLOW_RATE=0 docker compose up     # always fails
ERROR_RATE=0 SLOW_RATE=1 docker compose up     # always times out
```

### Without Docker

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.14 if it is missing, and Node.js 24 (24.15 or later) or 26. Run each part in its own terminal, starting from the root of the repository:

```sh
cd mock-vendor
cp .env.example .env
uv run --env-file .env uvicorn mock_vendor.main:create_app --factory --port 8001
```

```sh
cd backend
cp .env.example .env
uv run --env-file .env uvicorn main:create_app --factory --app-dir src --port 8000
```

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The API docs are at http://localhost:8000/docs for the backend and http://localhost:8001/docs for the mock vendor. The backend's and mock vendor's settings are in their `.env` files.

## Test it

From the root of the repository, with the tools listed under [Without Docker](#without-docker):

```sh
(cd mock-vendor && uv run pytest)
(cd backend && uv run pytest)      # includes end-to-end tests that start the mock vendor themselves
(cd frontend && npm install && npm test)
```

Other checks:

| Where                      | Commands                                                                              |
| -------------------------- | ------------------------------------------------------------------------------------- |
| `mock-vendor/`, `backend/` | `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`                  |
| `backend/`                 | `uv run lint-imports`, which fails if business code imports an adapter or a framework |
| `frontend/`                | `npm run lint`, `npm run typecheck`                                                   |

## How it is organised

The backend uses ports and adapters. Business rules do not depend on FastAPI or on the vendor, so replacing the mock with the real API should only affect settings and one adapter.

| Path                              | What                                                                          |
| --------------------------------- | ----------------------------------------------------------------------------- |
| `backend/src/quotes/domain/`      | Loan and quote types, and what makes a loan valid                             |
| `backend/src/quotes/application/` | The one use case, `generate_quote`, and the port it needs, `CommissionQuoter` |
| `backend/src/quotes/adapters/`    | The HTTP route and the client for the vendor's API                            |
| `backend/src/main.py`             | Reads settings and connects the parts                                         |
| `frontend/src/quotes/`            | The page, its input checks and its call to the backend                        |
| `mock-vendor/`                    | The mock API. It shares no code with the backend                              |

## Decisions

**The browser never calls the vendor.** The API key stays on the backend, and is never sent to the browser or logged.

**The vendor must be called over HTTPS.** The backend refuses to start with an `http://` vendor URL, because that would send the API key unencrypted. `ALLOW_HTTP_VENDOR=true` turns this off for the local mock, and must not be set in production.

**Errors are useful to staff without exposing the cause.** Every 5xx from the backend has a `requestId`, which the page shows as a reference. The same ID is on the backend's log lines for that request, from its calls to the vendor to the cause of the failure.

| What happens                                            | Backend's response                                                                           |
| ------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Loan details are invalid                                | 422, naming each field                                                                       |
| The vendor takes longer than `VENDOR_TIMEOUT_SECONDS`   | 504                                                                                          |
| The vendor fails, is unreachable or breaks the contract | 502                                                                                          |
| The vendor refuses our API key                          | 502. A 401 would tell staff that they are not signed in, when the fault is our configuration |

**Vendor requests are retried once, and only when the vendor is unlikely to have processed them.** That is when we could not connect or it responded with a 503, which we assume means the request was not processed. The contract has no idempotency key, so retrying after a timeout could create a second quote. The form keeps its values, so staff can choose to try again.

**The backend checks everything.** The form's checks are only for quick feedback. The vendor's responses are checked too, so a malformed one becomes an error and not a wrong commission on screen.

**There is no database.** Nothing in the brief needs quotes to be stored.

## Assumptions

The brief does not cover these points:

- The vendor's endpoint is `POST /commission-quotes`.
- `commissionRate` is a fraction of the loan amount: `0.015` is 1.5%. This needs confirming with the vendor, because getting it wrong would show staff the wrong rate.
- Amounts are in Australian dollars, shown as `$`, with at most two decimal places. The contract has no currency field, so this needs confirming with the vendor.
- Any amount above $0 and any term of at least one whole month is valid. No lending limits are given, so none are enforced.
- The mock's commission rates are made up.

## With more time

- Staff sign-in. Anyone who can reach the app can request quotes, so it must not be exposed as it is.
- Saved quotes, so staff can find an earlier one and see who requested it.
- Asking the vendor for an idempotency key, so that timeouts can be retried safely too.
- A circuit breaker, so a vendor outage fails quickly and does not make every user wait for the timeout.
- The vendor's API key in a secrets manager, and HTTPS between the browser, the frontend and the backend.
- Structured (JSON) logs, including the quote ID when one is generated.
- A CI pipeline running the checks above, and contract tests against the real API once it exists.

## How AI was used

I used Claude Code throughout.

- **Direction:** I chose the stack and gave Claude a reference architecture to follow. It proposed an approach, which I approved before any code was written.
- **Code:** Claude wrote most of the code, tests and documentation, one part at a time: the mock vendor, the backend, then the frontend.
- **Review:** I reviewed the parts as they were built and questioned the design. For example, Claude had added minimum and maximum loan limits that the brief does not ask for, and I had them removed. I also suggested retrying when the vendor cannot be reached or returns a 503, and questioned a string comparison used to check the vendor's URL, which led to validating all the settings at startup.
- **Checking:** Claude ran the tests and ran the app, including in a browser.
