CPP_BUILD := cpp/build
CPP_FILES := $(wildcard cpp/src/*.cpp cpp/src/*.h cpp/bench/*.cpp)
CLANG_FORMAT := uvx clang-format@23.1.5
UV :=  uv run --directory python

JOBS := $(shell nproc)

.PHONY: help setup build bench test lint lint-cpp lint-py format run clean

help:
	@echo "setup   install Python deps, Chromium and git hooks"  
	@echo "build   compile the C++ solver"
	@echo "bench   compile and benchmark the C++ solvers"
	@echo "test    build, then test the solver through pytest"
	@echo "lint    check C++ and Python"
	@echo "format  rewrite C++ and Python to the standard style"
	@echo "run     play today's puzzle without saving"
	@echo "clean   delete the C++ build"

setup:
	uv sync --directory python
	$(UV) playwright install chromium
	$(UV) pre-commit install --hook-type pre-commit --hook-type pre-push

build:
	cmake -S cpp -B $(CPP_BUILD) -DCMAKE_BUILD_TYPE=Release
	cmake --build $(CPP_BUILD) --target main build_trie --parallel $(JOBS)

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
	ENABLE_MONGO_WRITER=false $(UV) python -m squaredle

clean:
	rm -rf $(CPP_BUILD)