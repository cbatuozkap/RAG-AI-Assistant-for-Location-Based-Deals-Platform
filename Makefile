install:
	pip install -r requirements.txt

build:
	python scripts/build_index.py

rebuild:
	python scripts/rebuild_index.py

run:
	python src/assistant/responder.py

test:
	python -m pytest tests/

api:
	uvicorn api.main:app --reload
