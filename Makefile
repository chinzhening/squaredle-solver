CPP_BUILD := cpp/build
CPP_FILES := $(wildcard cpp/src/*.cpp cpp/src/*.h cpp/bench/*.cpp)
UV :=  uv run --directory python

JOBS := $(shell nproc)

.PHONY: help build test lint lint-cpp lint-py format run clean

help:
	@echo "build   compile the C++ solver"
	@echo "test    build, then test the solver through pytest"
	@echo "lint    check C++ and Python"
	@echo "format  rewrite C++ and Python to the standard style"
	@echo "run     play today's puzzle without saving"
	@echo "clean   delete the C++ build"

build:
	cmake -S cpp -B $(CPP_BUILD) -DCMAKE_BUILD_TYPE=Release
	cmake --build $(CPP_BUILD) --parallel $(JOBS)

test: build
	$(UV) pytest -v

lint: lint-cpp lint-py

lint-cpp:
	clang-format --dry-run --Werror $(CPP_FILES)

lint-py:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) mypy .

run: build
	ENABLE_MONGO_WRITER=false $(UV) python -m squaredle

format:
	clang-format -i $(CPP_FILES)
	$(UV) ruff format .

clean:
	rm -rf $(CPP_BUILD)