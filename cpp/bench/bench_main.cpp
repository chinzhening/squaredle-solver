/**
 * @file bench_main.cpp
 * @brief Google Benchmark harness for the solver.
 *
 * Links the same solver sources as the shipped binary and calls
 * `basic_solve_board` through the overload without SolveStats, so the timed
 * DFS is the one that runs in production. Each benchmark body is a template
 * over the trie type, so every trie is measured by the same code.
 *
 * Boards are read from the *.in fixtures in tests/boards before anything is
 * timed (SQUAREDLE_BOARD_DIR overrides the folder). A board is named by its
 * file name, so renaming a fixture renames its series.
 *
 * Benchmark keys are `<what>/<solver>[/<board>]`, lowercase, and permanent: a
 * key is never reused for a different measurement. Solvers are `pointer`,
 * `flat`, `sparse` and `linear`.
 *
 *   read_words                       read the word lists from disk
 *   build/<solver>                   words in memory -> trie
 *   serialize/<solver>               trie -> bytes
 *   deserialize/<solver>             bytes -> trie
 *   solve/<solver>/<board>           search only (linear: its whole scan)
 *   build_and_solve/<solver>/<board> read lists + build + solve (linear: lists + scan)
 *   load_artifact/sparse             read the artifact file, check it, deserialize
 *   load_and_solve/sparse/<board>    load_artifact + solve: a production run
 *   footprint/<solver>               counters only; the time is meaningless
 *
 * Every result carries `harness_version` and `wordlist_hash` in its context,
 * and every board benchmark carries `board=<hash>` as its label. Each result
 * row also records its own `time_unit`, which differs by benchmark (each unit
 * is chosen for readable console output). Consumers convert by that field and
 * never assume a unit. --benchmark_time_unit only sets the default for
 * benchmarks that register none, so it does not unify them.
 *
 * "End-to-end" is reserved for the perf repo's CLI measurements.
 */

#include <benchmark/benchmark.h>

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "board.h"
#include "flat_trie.h"
#include "io.h"
#include "linear_solver.h"
#include "solver.h"
#include "sparse_trie.h"
#include "trie.h"

namespace {

// A fixture's `<rating> <letters> <size>`, named by its file name without the extension.
struct Board {
    std::string name;
    std::string letters;
    std::string hash;
    int size = 0;
};

#ifndef BOARD_DIR
#define BOARD_DIR "tests/boards"
#endif

std::filesystem::path board_dir() {
    if (const char* env = std::getenv("SQUAREDLE_BOARD_DIR"); env && *env) return env;
    return BOARD_DIR;
}

std::string hex64(std::uint64_t value) {
    char out[17];
    std::snprintf(out, sizeof out, "%016llx", static_cast<unsigned long long>(value));
    return out;
}

// FNV-1a over the letters. Size follows from their count, so it is not mixed in.
std::string board_hash(const std::string& letters) {
    std::uint64_t h = 14695981039346656037ull;
    for (const char c : letters) {
        h ^= static_cast<unsigned char>(c);
        h *= 1099511628211ull;
    }
    return hex64(h);
}

/** Every *.in fixture, sorted by name so the registration order is stable. */
std::vector<Board> load_boards() {
    const auto dir = board_dir();
    std::vector<std::filesystem::path> files;
    for (const auto& entry : std::filesystem::directory_iterator(dir)) {
        if (entry.path().extension() == ".in") files.push_back(entry.path());
    }
    std::sort(files.begin(), files.end());

    std::vector<Board> boards;
    for (const auto& path : files) {
        std::ifstream in(path);
        double rating = 0;
        Board board;
        const bool ok = static_cast<bool>(in >> rating >> board.letters >> board.size);
        const auto cells = static_cast<std::size_t>(board.size) * board.size;
        const auto valid_letter = [](char c) { return (c >= 'A' && c <= 'Z') || c == '_'; };
        if (!ok || board.size < 3 || board.size > kMaxBoardSize || board.letters.size() != cells ||
            !std::all_of(board.letters.begin(), board.letters.end(), valid_letter)) {
            throw std::runtime_error("Malformed board fixture: " + path.string());
        }
        board.name = path.stem().string();
        board.hash = board_hash(board.letters);
        boards.push_back(std::move(board));
    }
    if (boards.empty()) {
        throw std::runtime_error("No board fixtures (*.in) in " + dir.string());
    }
    return boards;
}

const Board& find_board(const std::vector<Board>& boards, std::string_view name) {
    for (const Board& b : boards) {
        if (b.name == name) return b;
    }
    throw std::runtime_error("Board fixture not found: " + std::string(name));
}

// ---------------------------------------------------------------------------
// Representation traits
// ---------------------------------------------------------------------------

/**
 * @brief Per-representation glue: which automaton adapts it, and an O(1)
 * handle to keep a built trie from being optimised away.
 *
 * The handle has to be O(1): calling something like nodeCount() inside a
 * timed loop would fold an O(nodes) walk into the number being reported.
 */
template <typename T>
struct Representation;

template <>
struct Representation<Trie> {
    static constexpr std::string_view name = "pointer";
    using Automaton = TrieAutomaton;
    static const void* handle(const Trie& t) { return t.getRoot(); }
};

template <>
struct Representation<FlatTrie> {
    static constexpr std::string_view name = "flat";
    using Automaton = FlatTrieAutomaton;
    static const void* handle(const FlatTrie& t) { return t.nodes().data(); }
};

template <>
struct Representation<SparseTrie> {
    static constexpr std::string_view name = "sparse";
    using Automaton = SparseTrieAutomaton;
    static const void* handle(const SparseTrie& t) { return t.nodes().data(); }
};

template <typename T>
using AutomatonFor = typename Representation<T>::Automaton;

constexpr double kBytesPerMiB = 1024.0 * 1024.0;
constexpr int kHarnessVersion = 1;

// Shared so each benchmark times its own work and not another trie build.
const std::vector<std::string>& shared_words() {
    static const std::vector<std::string> words = read_words_from_files();
    return words;
}

template <typename T>
const T& shared_trie() {
    static const T trie = T::from_words(shared_words());
    return trie;
}

struct TempArtifact {
    std::filesystem::path path;

    TempArtifact() : path(std::filesystem::temp_directory_path() / "squaredle-bench.trie") {
        save_trie(path, shared_trie<SparseTrie>(), wordlist_hash(shared_words()));
    }
    ~TempArtifact() {
        std::error_code ec;
        std::filesystem::remove(path, ec);
    }
    TempArtifact(const TempArtifact&) = delete;
    TempArtifact& operator=(const TempArtifact&) = delete;
};

const std::filesystem::path& shared_artifact() {
    static const TempArtifact artifact;
    return artifact.path;
}

// ---------------------------------------------------------------------------
// Benchmarks
// ---------------------------------------------------------------------------

/** Board shape as counters, and the board's hash as the label. */
void describe_board(benchmark::State& state, const Board& board) {
    const auto blanks = std::count(board.letters.begin(), board.letters.end(), '_');
    state.counters["size"] = static_cast<double>(board.size);
    state.counters["blanks"] = static_cast<double>(blanks);
    state.counters["cells"] = static_cast<double>(board.letters.size() - blanks);
    state.SetLabel("board=" + board.hash);
}

/** Read the word lists from disk: file I/O and line parsing, no trie. */
void BM_ReadWords(benchmark::State& state) {
    for (auto _ : state) {
        std::vector<std::string> words = read_words_from_files();
        benchmark::DoNotOptimize(words);
    }
}

/** Words in memory to trie, against words read once outside the timed region. */
template <typename T>
void BM_Build(benchmark::State& state) {
    const auto& words = shared_words();

    for (auto _ : state) {
        T trie = T::from_words(words);
        benchmark::DoNotOptimize(Representation<T>::handle(trie));
    }
}

/** Serialize only, against a trie built once outside the timed region. */
template <typename T>
void BM_Serialize(benchmark::State& state) {
    const T& trie = shared_trie<T>();

    for (auto _ : state) {
        auto bytes = trie.serialize();
        benchmark::DoNotOptimize(bytes);
    }
    // Size is reported, never timed.
    state.counters["bytes"] = static_cast<double>(trie.serialize().size());
}

/** Deserialize only, against a buffer produced once outside the timed region. */
template <typename T>
void BM_Deserialize(benchmark::State& state) {
    const T& trie = shared_trie<T>();
    const auto bytes = trie.serialize();

    for (auto _ : state) {
        T restored = T::deserialize(bytes);
        benchmark::DoNotOptimize(Representation<T>::handle(restored));
    }
    state.counters["bytes"] = static_cast<double>(bytes.size());
}

/** Search only, against a trie built once outside the timed region. */
template <typename T>
void BM_Solve(benchmark::State& state, Board board) {
    const T& trie = shared_trie<T>();
    const AutomatonFor<T> automaton{trie};
    const std::string letters = board.letters;

    for (auto _ : state) {
        auto words = basic_solve_board(automaton, letters, board.size);
        benchmark::DoNotOptimize(words);
    }

    // Counters come from a separate untimed run through the SolveStats
    // overload. The timed loop above must keep using the counter-free
    // overload, or the increments land in the inner loop being measured.
    SolveStats stats;
    const auto words = basic_solve_board(automaton, letters, board.size, stats);
    state.counters["words"] = static_cast<double>(words.size());
    state.counters["transitions"] = static_cast<double>(stats.transitions);
    describe_board(state, board);
}

/** Linear solve only, against words read once outside the timed region. */
void BM_LinearSolve(benchmark::State& state, Board board) {
    const auto& words = shared_words();
    const std::string letters = board.letters;

    for (auto _ : state) {
        auto found = linear_solve(words, letters, board.size);
        benchmark::DoNotOptimize(found);
    }

    // Same counter as BM_Solve, so the trie and linear rows can be checked
    // against each other.
    state.counters["words"] = static_cast<double>(linear_solve(words, letters, board.size).size());
    describe_board(state, board);
}

/** Read the lists, build the trie, solve: everything a run without an artifact does. */
template <typename T>
void BM_BuildAndSolve(benchmark::State& state, Board board) {
    const std::string letters = board.letters;

    for (auto _ : state) {
        T trie = T::from_words(read_words_from_files());
        const AutomatonFor<T> automaton{trie};
        auto words = basic_solve_board(automaton, letters, board.size);
        benchmark::DoNotOptimize(words);
    }
    describe_board(state, board);
}

/** Read the lists, scan them. The linear counterpart of BM_BuildAndSolve. */
void BM_LinearBuildAndSolve(benchmark::State& state, Board board) {
    const std::string letters = board.letters;

    for (auto _ : state) {
        const auto words = read_words_from_files();
        auto found = linear_solve(words, letters, board.size);
        benchmark::DoNotOptimize(found);
    }
    describe_board(state, board);
}

/**
 * @brief Production's load path: read the artifact file, check it, deserialize.
 *
 * The file is in the page cache after the first iteration, so this is the
 * warm-cache cost. A cold read from disk belongs to the perf repo's CLI
 * measurements, which start a fresh process.
 */
void BM_LoadArtifact(benchmark::State& state) {
    const auto& path = shared_artifact();

    for (auto _ : state) {
        SparseTrie trie = load_trie(path);
        benchmark::DoNotOptimize(Representation<SparseTrie>::handle(trie));
    }
    state.counters["bytes"] = static_cast<double>(std::filesystem::file_size(path));
}

/** What a production run does: load the artifact, then solve. */
void BM_LoadAndSolve(benchmark::State& state, Board board) {
    const auto& path = shared_artifact();
    const std::string letters = board.letters;

    for (auto _ : state) {
        const SparseTrie trie = load_trie(path);
        const SparseTrieAutomaton automaton{trie};
        auto words = basic_solve_board(automaton, letters, board.size);
        benchmark::DoNotOptimize(words);
    }
    describe_board(state, board);
}

/**
 * @brief Structural size of one built trie: node count and serialized size.
 *
 * Only the counters matter. The loop is empty, so the reported time is
 * meaningless; the trie is the shared one, so nothing is rebuilt here.
 */
template <typename T>
void BM_Footprint(benchmark::State& state) {
    const T& trie = shared_trie<T>();

    state.counters["nodes"] = static_cast<double>(trie.nodeCount());
    state.counters["serialized_mib"] = static_cast<double>(trie.serialize().size()) / kBytesPerMiB;

    for (auto _ : state) {
        benchmark::DoNotOptimize(Representation<T>::handle(trie));
    }
}

// build_and_solve runs for tens of milliseconds per iteration, so it covers
// one board per size (3x3 to 10x10) plus a second 4x4 rather than every
// fixture. The linear/sparse cold-start crossover sits around 4x4-5x5.
// A name that no longer matches a fixture fails at start-up.
constexpr std::array<std::string_view, 9> kBuildAndSolveBoards = {
    "express-3x3-a", "standard-4x4-a",   "benchmark-4x4",    "standard-5x5-a",  "benchmark-6x6",
    "benchmark-7x7", "generated-8x8-s1", "generated-9x9-s1", "benchmark-10x10",
};

template <typename T>
void register_trie(const std::vector<Board>& boards, const std::vector<Board>& subset) {
    using benchmark::RegisterBenchmark;
    const std::string solver(Representation<T>::name);

    RegisterBenchmark("build/" + solver, BM_Build<T>)->Unit(benchmark::kMillisecond);
    RegisterBenchmark("serialize/" + solver, BM_Serialize<T>)->Unit(benchmark::kMillisecond);
    RegisterBenchmark("deserialize/" + solver, BM_Deserialize<T>)->Unit(benchmark::kMillisecond);
    for (const Board& b : boards) {
        RegisterBenchmark("solve/" + solver + "/" + b.name, BM_Solve<T>, b)
            ->Unit(benchmark::kMicrosecond);
    }
    for (const Board& b : subset) {
        RegisterBenchmark("build_and_solve/" + solver + "/" + b.name, BM_BuildAndSolve<T>, b)
            ->Unit(benchmark::kMillisecond);
    }
    RegisterBenchmark("footprint/" + solver, BM_Footprint<T>);
}

void register_benchmarks(const std::vector<Board>& boards) {
    using benchmark::RegisterBenchmark;

    std::vector<Board> subset;
    for (const std::string_view stem : kBuildAndSolveBoards) {
        subset.push_back(find_board(boards, stem));
    }

    RegisterBenchmark("read_words", BM_ReadWords)->Unit(benchmark::kMillisecond);

    register_trie<Trie>(boards, subset);
    register_trie<FlatTrie>(boards, subset);
    register_trie<SparseTrie>(boards, subset);

    // The artifact is a sparse-trie format, so these exist for sparse only.
    RegisterBenchmark("load_artifact/sparse", BM_LoadArtifact)->Unit(benchmark::kMicrosecond);
    for (const Board& b : subset) {
        RegisterBenchmark("load_and_solve/sparse/" + b.name, BM_LoadAndSolve, b)
            ->Unit(benchmark::kMicrosecond);
    }

    // Linear solver: no trie, so no build, serialize or footprint series.
    for (const Board& b : boards) {
        RegisterBenchmark("solve/linear/" + b.name, BM_LinearSolve, b)
            ->Unit(benchmark::kMicrosecond);
    }
    for (const Board& b : subset) {
        RegisterBenchmark("build_and_solve/linear/" + b.name, BM_LinearBuildAndSolve, b)
            ->Unit(benchmark::kMillisecond);
    }
}

}  // namespace

// Hand-rolled equivalent of BENCHMARK_MAIN(), so registration can run first.
int main(int argc, char** argv) {
    try {
        register_benchmarks(load_boards());

        shared_trie<Trie>();
        shared_trie<FlatTrie>();
        shared_trie<SparseTrie>();
    } catch (const std::exception& e) {
        std::cerr << "bench: " << e.what() << "\n";
        return 1;
    }

    benchmark::Initialize(&argc, argv);
    if (benchmark::ReportUnrecognizedArguments(argc, argv)) {
        return 1;
    }
    benchmark::AddCustomContext("harness_version", std::to_string(kHarnessVersion));
    benchmark::AddCustomContext("wordlist_hash", hex64(wordlist_hash(shared_words())));
    benchmark::RunSpecifiedBenchmarks();
    benchmark::Shutdown();
    return 0;
}
