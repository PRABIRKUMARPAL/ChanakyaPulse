# ChanakyaPulse
AI-powered financial intelligence platform integrating machine learning, quantitative analytics, financial NLP, predictive modeling, portfolio optimization, and autonomous AI agents with high-performance Rust/WebAssembly computation.

## Python tests

Install backend and test dependencies, then run backend tests that do not need a
database with:

```sh
python -m pip install -r backend/requirements.txt -r requirements-test.txt
python -m pytest -q backend/tests -m "not postgres"
```

The PostgreSQL integration tests are marked `postgres` and run migrations and
delete database rows. They require the exact local PostgreSQL target
`chanakya_test` plus an explicit confirmation variable; never point them at a
production, remote, or shared database:

```sh
export DATABASE_URL=postgresql+psycopg2://localhost:5432/chanakya_test
export CHANAKYAPULSE_TEST_DATABASE_CONFIRMATION=I_UNDERSTAND_THIS_DATABASE_WILL_BE_CLEARED
python -m pytest -q backend/tests -m postgres
```

Without `DATABASE_URL`, all backend tests still collect; running the PostgreSQL
tests fails with an explicit configuration error rather than skipping them.
CI provisions a disposable PostgreSQL service and runs the complete backend
suite.
