.PHONY: test site seed status run clean
PY=.venv/bin/python

test:
	$(PY) -m pytest

seed:
	$(PY) scripts/seed_demo.py

site:
	$(PY) -m autopilot build-site

status:
	$(PY) -m autopilot status

run:   # make run JOB=report
	$(PY) -m autopilot $(JOB)

clean:
	rm -rf site .pytest_cache
