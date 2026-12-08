PY ?= python3
API = apps/api

.PHONY: api-install api-migrate api worker api-test shared-test mobile mobile-test mobile-typecheck

api-install:
	cd $(API) && $(PY) -m venv .venv && .venv/bin/pip install -e ".[dev]"

api-migrate:
	cd $(API) && .venv/bin/alembic upgrade head

api:
	cd $(API) && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	cd $(API) && .venv/bin/python -m app.worker

api-test:
	cd $(API) && .venv/bin/pytest

shared-test:
	cd packages/shared && npm test

mobile:
	cd apps/mobile && npx expo start --dev-client

mobile-test:
	npm test -w apps/mobile

mobile-typecheck:
	npm run typecheck -w apps/mobile
