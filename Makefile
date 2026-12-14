.RECIPEPREFIX := >
SHELL := /bin/bash
.SHELLFLAGS := -e -o pipefail -c
PY := .venv/bin/python
RERUN := research/results_rerun
export HF_HUB_DOWNLOAD_TIMEOUT ?= 120
export HF_HUB_ETAG_TIMEOUT ?= 60

.PHONY: help setup data test experiments compare

help:
> @echo "make setup        create .venv and install dependencies"
> @echo "make data         extract features, review counts and submitters (slow, resumable)"
> @echo "make test         unit tests, plus check that findings.md numbers appear in the logs"
> @echo "make experiments  rerun every experiment into $(RERUN)/"
> @echo "make compare      compare the rerun logs with the committed ones in research/results/"

setup:
> python3 -m venv .venv
> .venv/bin/pip install -r research/requirements.txt

data:
> $(PY) research/aidev_extract_size.py
> $(PY) research/aidev_extract_reviews.py
> $(PY) research/aidev_extract_size_v3.py
> $(PY) research/aidev_submitters.py

test:
> $(PY) -m pytest research/tests -q
> $(PY) research/check_numbers.py

experiments:
> mkdir -p $(RERUN)
> $(PY) research/aidev_v3_inspect.py 2>&1 | tee $(RERUN)/v3_inspect.log
> $(PY) research/aidev_v3_effort_check.py 2>&1 | tee $(RERUN)/v3_effort_check.log
> $(PY) research/aidev_experiment2.py 2>&1 | tee $(RERUN)/exp2.log
> $(PY) research/aidev_experiment3.py 2>&1 | tee $(RERUN)/exp3.log
> $(PY) research/aidev_experiment3b.py 2>&1 | tee $(RERUN)/exp3b.log
> $(PY) research/aidev_experiment3c.py 2>&1 | tee $(RERUN)/exp3c.log
> $(PY) research/aidev_experiment3d.py 2>&1 | tee $(RERUN)/exp3d.log
> $(PY) research/aidev_experiment4.py 2>&1 | tee $(RERUN)/exp4.log
> $(PY) research/aidev_experiment5.py 2>&1 | tee $(RERUN)/exp5.log
> $(PY) research/aidev_experiment6.py 2>&1 | tee $(RERUN)/exp6.log
> $(PY) research/aidev_experiment7.py 2>&1 | tee $(RERUN)/exp7.log
> $(PY) research/aidev_experiment8.py 2>&1 | tee $(RERUN)/exp8.log
> $(PY) research/aidev_experiment9.py 2>&1 | tee $(RERUN)/exp9.log

compare:
> $(PY) research/compare_logs.py
