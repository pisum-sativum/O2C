# O2C Capstone: SAP SD + FI + BDC + FastAPI ERP

An end-to-end Order-to-Cash (O2C) simulation project that combines SAP process theory with a working ERP-like implementation.

## What this project includes

- SAP SD flow mapping (XD01, VA01, VL01N, VL02N, VF01)
- SAP FI simulation (F-28 + journal postings)
- FastAPI microservice backend with validation and status transitions
- Background workflow jobs via Celery + Redis
- KPI analytics layer (simulated SAP Business Data Cloud outcomes)
- Dockerized deployment and pytest-based integration test

## Tech stack

- Backend: FastAPI
- ORM/DB: SQLAlchemy + SQLite (PostgreSQL-ready)
- Queue: Celery + Redis
- Analytics: API-based KPI endpoints (BDC simulation)
- Containerization: Docker / docker-compose
- Frontend: React + Vite dashboard

## Quick start (local)

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Seed demo master data:

```bash
python scripts/seed_demo.py
```

3. Start API:

```bash
uvicorn app.main:app --reload
```

4. (Optional) Start Redis + Celery worker for background automation:

```bash
docker compose up redis -d
celery -A app.tasks worker --loglevel=info
```

5. Open docs:

- Swagger UI: `http://127.0.0.1:8000/docs`

## Frontend (React)

1. Install frontend dependencies:

```bash
cd frontend
npm install
```

2. (Optional) configure API base:

```bash
cp .env.example .env
```

3. Start frontend:

```bash
npm run dev
```

4. Open frontend:

- `http://127.0.0.1:5173`

Note: The frontend expects backend API at `http://127.0.0.1:8000` by default.

## Docker run

```bash
docker compose up --build
```

## O2C API map

- `POST /customers` → XD01 equivalent
- `POST /orders` → VA01 equivalent (credit + ATP + pricing)
- `POST /deliveries` → VL01N equivalent
- `POST /deliveries/{delivery_id}/post-goods-issue` → VL02N (PGI)
- `POST /invoices` → VF01 equivalent
- `POST /payments` → F-28 equivalent

## Key business logic implemented

- Credit check against customer credit limit
- ATP stock validation before confirmation
- Pricing: subtotal, discount, GST tax breakup
- Status flow:
  - `CREATED -> CONFIRMED -> SHIPPED -> INVOICED -> PAID`
- FI postings:
  - PGI: COGS Dr / Inventory Cr
  - Invoice: AR Dr / Revenue Cr / GST Output Cr
  - Payment: Bank Dr / AR Cr

## Analytics endpoints

- `GET /analytics/kpis`
- `GET /analytics/customer-insights`
- `GET /sap-bdc/before-after`
- `GET /fi/journal-entries`

## Testing

```bash
pytest -q
```

## Project structure

- `app/main.py` - API routes and orchestration
- `app/models.py` - SQLAlchemy entities
- `app/business.py` - SAP-like business rules and FI logic
- `app/schemas.py` - Pydantic DTOs
- `app/tasks.py` - Celery tasks
- `scripts/seed_demo.py` - demo data seed
- `tests/test_o2c_flow.py` - end-to-end O2C flow test
- `docs/Capstone_Report.md` - full submission-ready report
- `frontend/` - React O2C control tower UI
