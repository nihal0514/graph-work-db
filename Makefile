PYTHON ?= .venv/bin/python
PIP    ?= .venv/bin/pip

.PHONY: venv install data up down wait run smoke report charts all clean

venv:
	python3.12 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

install: venv

data:
	$(PYTHON) -m bench download

up:
	docker compose up -d

down:
	docker compose down

wait:
	$(PYTHON) -m bench wait

run:
	$(PYTHON) -m bench run --platforms neo4j,memgraph,falkordb,age,cognodb

local:
	$(PYTHON) -m bench run --platforms neo4j,memgraph,falkordb,age

cognodb:
	$(PYTHON) -m bench run --platforms cognodb

smoke:
	$(PYTHON) -m bench run --platforms neo4j,memgraph,falkordb,age --quick

report:
	$(PYTHON) -m bench report
	$(PYTHON) -m bench charts

all: data up wait local report

clean:
	docker compose down -v
	rm -rf data/raw data/processed results/*.json results/*.md charts/*.png
