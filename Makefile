CPP_BUILD := cpp/build
CPP_FILES := $(wildcard cpp/src/*.cpp cpp/src/*.h cpp/bench/*.cpp)
CLANG_FORMAT := uvx clang-format@23.1.5
UV :=  uv run --directory python

WORDLIST_DIR := $(or $(SQUAREDLE_WORDLIST_DIR),cpp/data/wordlists)
TRIE := $(CPP_BUILD)/words.trie

JOBS := $(shell nproc)

.PHONY: help setup build bench test lint lint-cpp lint-py format run clean fixture genboard

help:
	@echo "setup    install Python deps, Chromium and git hooks"  
	@echo "build    compile the C++ solver and build the trie artifact"
	@echo "bench    compile and benchmark the C++ solvers"
	@echo "test     build, then test the solver through pytest"
	@echo "lint     check C++ and Python"
	@echo "format   rewrite C++ and Python to the standard style"
	@echo "run      play today's puzzle without saving"
	@echo "clean    delete the C++ build"
	@echo "fixture  add a board from a puzzle link: make fixture URL=<link> [NAME=<name>]"
	@echo "genboard add a seeded random board: make genboard SIZE=8 SEED=1 [BLANKS=k]"

setup:
	uv sync --directory python
	$(UV) playwright install chromium
	$(UV) pre-commit install --hook-type pre-commit --hook-type pre-push

build:
	cmake -S cpp -B $(CPP_BUILD) -DCMAKE_BUILD_TYPE=Release
	cmake --build $(CPP_BUILD) --target main build_trie --parallel $(JOBS)
	$(MAKE) $(TRIE)

# Rebuilt when a word list or build_trie changes.
$(TRIE): $(CPP_BUILD)/build_trie $(wildcard $(WORDLIST_DIR)/*.txt)
	@test -f $(WORDLIST_DIR)/NWL2023.txt || { echo "no word lists in $(WORDLIST_DIR); not building $(TRIE)"; exit 0; }
	SQUAREDLE_WORDLIST_DIR=$(WORDLIST_DIR) $(CPP_BUILD)/build_trie $@

bench:
	cmake -S cpp -B $(CPP_BUILD) -DCMAKE_BUILD_TYPE=Release -DBUILD_BENCHMARKS=ON
	cmake --build $(CPP_BUILD) --target bench --parallel $(JOBS)
	$(CPP_BUILD)/bench $(ARGS)

test: build
	$(UV) pytest -v

lint: lint-cpp lint-py

lint-cpp:
	$(CLANG_FORMAT) --dry-run --Werror $(CPP_FILES)

lint-py:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) mypy .

format:
	$(CLANG_FORMAT) -i $(CPP_FILES)
	$(UV) ruff check --fix --select I .
	$(UV) ruff format .

run: build
	$(UV) python -m squaredle

clean:
	rm -rf $(CPP_BUILD)

fixture: build
	@test -n "$(URL)" || { echo "usage: make fixture URL=<puzzle link> [NAME=<name>]"; exit 1; }
	$(UV) python -m squaredle fixture add "$(URL)" $(if $(NAME),--name $(NAME)) $(ARGS)

genboard: build
	@test -n "$(SIZE)" -a -n "$(SEED)" || { echo "usage: make genboard SIZE=8 SEED=1 [BLANKS=k]"; exit 1; }
	$(UV) python -m squaredle fixture generate $(SIZE) --seed $(SEED) $(if $(BLANKS),--blanks $(BLANKS)) $(ARGS)