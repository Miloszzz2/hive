.PHONY: dev ui test web

dev:
	./scripts/dev.sh

ui:
	cd web && npm install && npm run build
	python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8000

web:
	cd web && npm install && npm test && npm run build

test:
	python3 -m pytest
	cd web && npm test
