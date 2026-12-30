# ChanakyaPulse
AI-powered financial intelligence platform integrating machine learning, quantitative analytics, financial NLP, predictive modeling, portfolio optimization, and autonomous AI agents with high-performance Rust/WebAssembly computation.

## Python tests

Install backend and test dependencies, then run backend tests that do not need a
database with:

```sh
python -m pip install -r backend/requirements.txt -r requirements-test.txt
python -m pytest -q backend/tests -m "not postgres"
```

The PostgreSQL integration tests are marked `postgres` and require `DATABASE_URL`
to point to a disposable PostgreSQL database whose name contains `test`. They
run migrations and delete test rows, so never point them at a production or
shared database:

```sh
export DATABASE_URL=postgresql+psycopg2://test_user:test_password@localhost:5432/chanakya_test
python -m pytest -q backend/tests -m postgres
```

Without `DATABASE_URL`, all backend tests still collect; running the PostgreSQL
tests fails with an explicit configuration error rather than skipping them.
CI provisions a disposable PostgreSQL service and runs the complete backend
suite.
