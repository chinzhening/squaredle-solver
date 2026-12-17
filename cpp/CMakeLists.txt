cmake_minimum_required(VERSION 3.20)
project(SquaredleSolver VERSION 0.1.0)

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Default to Release when no build type is specified
if (NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# Off by default: keeps the shipped build and CI dependency-free.
option(BUILD_BENCHMARKS "Build the Google Benchmark micro-benchmark target" OFF)

if (BUILD_BENCHMARKS)
    # Must precede include(FetchContent), which seeds this cache entry itself.
    # Lives outside the build tree so `make clean` keeps the download.
    set(FETCHCONTENT_BASE_DIR "${PROJECT_SOURCE_DIR}/.deps"
        CACHE PATH "Where FetchContent stores downloaded dependencies")

    include(FetchContent)

    # Library only; testing would drag in GoogleTest.
    set(BENCHMARK_ENABLE_TESTING     OFF CACHE BOOL "" FORCE)
    set(BENCHMARK_ENABLE_GTEST_TESTS OFF CACHE BOOL "" FORCE)
    set(BENCHMARK_ENABLE_INSTALL     OFF CACHE BOOL "" FORCE)
    set(BENCHMARK_INSTALL_DOCS       OFF CACHE BOOL "" FORCE)
    # GCC 16 outpaces this release; don't fail on upstream warnings.
    set(BENCHMARK_ENABLE_WERROR      OFF CACHE BOOL "" FORCE)

    FetchContent_Declare(
        googlebenchmark
        GIT_REPOSITORY https://github.com/google/benchmark.git
        GIT_TAG        v1.9.5
        GIT_SHALLOW    TRUE
    )
    FetchContent_MakeAvailable(googlebenchmark)
endif()

# Solver sources live in one library so `main` and `bench` provably share
# them: there is no build-type or define that applies to only one of the two.
add_library(solver_core STATIC
    src/trie.cpp
    src/flat_trie.cpp
    src/sparse_trie.cpp
    src/linear_solver.cpp
    src/io.cpp
)

target_compile_features(solver_core PUBLIC cxx_std_23)

target_include_directories(solver_core PUBLIC ${PROJECT_SOURCE_DIR}/src)
target_compile_options(solver_core PUBLIC -Wall -Wextra -Wpedantic)

# Default word list folder, compiled in as DATA_DIR. Change it at configure time
# with -DSQUAREDLE_DATA_DIR=...; at run time SQUAREDLE_WORDLIST_DIR overrides it.
set(SQUAREDLE_DATA_DIR "${PROJECT_SOURCE_DIR}/data/wordlists" CACHE PATH "Word list folder")
# Default trie artifact path, compiled in as TRIE_PATH: beside the binary. Change
# it at configure time with -DSQUAREDLE_TRIE_PATH=...; at run time
# SQUAREDLE_TRIE_PATH overrides it. Generate the file with build_trie.
set(SQUAREDLE_TRIE_PATH "${CMAKE_BINARY_DIR}/words.trie" CACHE FILEPATH "Trie artifact path")
target_compile_definitions(solver_core PRIVATE
    DATA_DIR="${SQUAREDLE_DATA_DIR}"
    TRIE_PATH="${SQUAREDLE_TRIE_PATH}"
)

add_executable(main src/main.cpp)
target_link_libraries(main PRIVATE solver_core)

add_executable(build_trie src/build_trie.cpp)
target_link_libraries(build_trie PRIVATE solver_core)
set_target_properties(build_trie PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
)

set_target_properties(main PROPERTIES
    OUTPUT_NAME "main"
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
)

if (BUILD_BENCHMARKS)
    add_executable(bench bench/bench_main.cpp)
    set(SQUAREDLE_BOARD_DIR "${PROJECT_SOURCE_DIR}/../tests/boards" CACHE PATH "Board fixture folder")
    target_compile_definitions(bench PRIVATE BOARD_DIR="${SQUAREDLE_BOARD_DIR}")
    target_link_libraries(bench PRIVATE solver_core benchmark::benchmark)
    set_target_properties(bench PROPERTIES
        RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
    )
endif()
