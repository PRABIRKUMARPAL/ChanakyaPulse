# ChanakyaPulse

Stock tracking and portfolio app: Next.js frontend, FastAPI backend, PostgreSQL.

## Deploy on Render
1. In Render choose **New > Blueprint** and select this repository (`render.yaml`).
2. When asked, set `CORS_ORIGINS` to the web address (`https://chanakya-web.onrender.com`)
   and `NEXT_PUBLIC_API_URL` to the API address plus `/api/v1`
   (`https://chanakya-api.onrender.com/api/v1`).
3. If Render gives a service a different address, correct the value and redeploy.

Free Render databases expire 30 days after creation. Use a paid one for real users.

## Deploy on your own server
    cp .env.example .env   # fill in DB_PASSWORD and SECRET_KEY
    docker compose -f docker-compose.deploy.yml up -d --build

Put HTTPS (a reverse proxy) in front before real users sign in.

## Tests
    pip install -r backend/requirements-dev.txt
    python -m pytest backend/tests

## Not included yet
ML service deployment, password reset, email verification, login rate limiting,
server-side watchlists, backups and monitoring.
