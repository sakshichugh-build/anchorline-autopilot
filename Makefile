.PHONY: test site seed status run send-test clean
PY=.venv/bin/python

test:
	$(PY) -m pytest

seed:
	$(PY) scripts/seed_demo.py

send-test:   # fire one real report to REPORT_TO to prove Gmail works
	$(PY) scripts/send_test_email.py

site:
	$(PY) -m autopilot build-site

status:
	$(PY) -m autopilot status

run:   # make run JOB=report
	$(PY) -m autopilot $(JOB)

clean:
	rm -rf site .pytest_cache
