PY ?= python3

.PHONY: help venv test sample clean

help:
	@echo "make venv     - create .venv and install dependencies"
	@echo "make test     - run the test suite"
	@echo "make sample   - rebuild examples/sample.docx and convert it"
	@echo "make clean    - remove build and output files"

venv:
	$(PY) -m venv .venv
	./.venv/bin/pip install --upgrade pip
	./.venv/bin/pip install -r requirements.txt
	@echo "Now run: source .venv/bin/activate"

test:
	$(PY) -m unittest discover -s tests -t . -v

sample:
	$(PY) examples/make_sample_docx.py
	$(PY) -m nspiremath convert examples/sample.docx -o out --emit all

clean:
	rm -rf out build dist *.egg-info
	find . -name __pycache__ -type d -exec rm -rf {} +
