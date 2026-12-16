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
 */

#include <benchmark/benchmark.h>

#include <algorithm>
#include <cstddef>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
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
    int size = 0;
};

#ifndef BOARD_DIR
#define BOARD_DIR "tests/boards"
#endif

std::filesystem::path board_dir() {
    if (const char* env = std::getenv("SQUAREDLE_BOARD_DIR"); env && *env) return env;
    return BOARD_DIR;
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
    using Automaton = TrieAutomaton;
    static const void* handle(const Trie& t) { return t.getRoot(); }
};

template <>
struct Representation<FlatTrie> {
    using Automaton = FlatTrieAutomaton;
    static const void* handle(const FlatTrie& t) { return t.nodes().data(); }
};

template <>
struct Representation<SparseTrie> {
    using Automaton = SparseTrieAutomaton;
    static const void* handle(const SparseTrie& t) { return t.nodes().data(); }
};

template <typename T>
using AutomatonFor = typename Representation<T>::Automaton;

constexpr double kBytesPerMiB = 1024.0 * 1024.0;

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

// ---------------------------------------------------------------------------
// Benchmarks
// ---------------------------------------------------------------------------

/** Read the word lists and build the trie. Representation-independent I/O included. */
template <typename T>
void BM_Load(benchmark::State& state) {
    for (auto _ : state) {
        T trie = T::from_words(read_words_from_files());
        benchmark::DoNotOptimize(Representation<T>::handle(trie));
    }
}

/** Load split: just the file I/O and line parsing, no trie insertion. */
void BM_ReadWordLists(benchmark::State& state) {
    for (auto _ : state) {
        std::vector<std::string> words = read_words_from_files();
        benchmark::DoNotOptimize(words);
    }
}

/** Load split: just insertion, against words read once outside the timed region. */
template <typename T>
void BM_Insert(benchmark::State& state) {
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
}

/** Load plus solve -- the number that actually matters. */
template <typename T>
void BM_EndToEnd(benchmark::State& state, Board board) {
    const std::string letters = board.letters;

    for (auto _ : state) {
        T trie = T::from_words(read_words_from_files());
        const AutomatonFor<T> automaton{trie};
        auto words = basic_solve_board(automaton, letters, board.size);
        benchmark::DoNotOptimize(words);
    }
}

/**
 * @brief Structural size of one built trie: node count and serialized size.
 *
 * Registered with a single iteration: the reported time is meaningless here,
 * only the counters matter.
 */
template <typename T>
void BM_Footprint(benchmark::State& state) {
    const auto& words = shared_words();

    for (auto _ : state) {
        T trie = T::from_words(words);

        state.counters["nodes"] = static_cast<double>(trie.nodeCount());
        state.counters["serialized_mib"] =
            static_cast<double>(trie.serialize().size()) / kBytesPerMiB;

        benchmark::DoNotOptimize(Representation<T>::handle(trie));
    }
}

template <typename T>
void register_solves(const std::string& prefix, const std::vector<Board>& boards) {
    for (const Board& b : boards) {
        benchmark::RegisterBenchmark(prefix + b.name, BM_Solve<T>, b)
            ->Unit(benchmark::kMicrosecond);
    }
}

void register_benchmarks(const std::vector<Board>& boards) {
    using benchmark::RegisterBenchmark;
    const auto ms = benchmark::kMillisecond;
    const auto us = benchmark::kMicrosecond;

    // The end-to-end benchmarks run for tens of milliseconds each, so they use
    // one board for now; the harness rework gives them their own selection.
    const Board& e2e = find_board(boards, "benchmark-4x4");

    // Pointer trie
    RegisterBenchmark("BM_LoadWordTrie", BM_Load<Trie>)->Unit(ms);
    RegisterBenchmark("BM_ReadWordLists", BM_ReadWordLists)->Unit(ms);
    RegisterBenchmark("BM_InsertWordsIntoTrie", BM_Insert<Trie>)->Unit(ms);
    RegisterBenchmark("BM_SerializeTrie", BM_Serialize<Trie>)->Unit(ms);
    RegisterBenchmark("BM_DeserializeTrie", BM_Deserialize<Trie>)->Unit(ms);
    register_solves<Trie>("BM_SolveBoard/", boards);
    RegisterBenchmark("BM_EndToEnd/" + e2e.name, BM_EndToEnd<Trie>, e2e)->Unit(ms);
    RegisterBenchmark("BM_Footprint/pointer", BM_Footprint<Trie>)->Unit(ms)->Iterations(1);

    // Flat-array trie
    RegisterBenchmark("BM_LoadFlatWordTrie", BM_Load<FlatTrie>)->Unit(ms);
    RegisterBenchmark("BM_InsertWordsIntoFlatTrie", BM_Insert<FlatTrie>)->Unit(ms);
    RegisterBenchmark("BM_SerializeFlatTrie", BM_Serialize<FlatTrie>)->Unit(ms);
    RegisterBenchmark("BM_DeserializeFlatTrie", BM_Deserialize<FlatTrie>)->Unit(ms);
    register_solves<FlatTrie>("BM_SolveFlatBoard/", boards);
    RegisterBenchmark("BM_EndToEndFlat/" + e2e.name, BM_EndToEnd<FlatTrie>, e2e)->Unit(ms);
    RegisterBenchmark("BM_Footprint/flat", BM_Footprint<FlatTrie>)->Unit(ms)->Iterations(1);

    // Sparse (bitmap) trie -- bulk built, so Insert measures sort + build.
    RegisterBenchmark("BM_LoadSparseWordTrie", BM_Load<SparseTrie>)->Unit(ms);
    RegisterBenchmark("BM_InsertWordsIntoSparseTrie", BM_Insert<SparseTrie>)->Unit(ms);
    RegisterBenchmark("BM_SerializeSparseTrie", BM_Serialize<SparseTrie>)->Unit(ms);
    RegisterBenchmark("BM_DeserializeSparseTrie", BM_Deserialize<SparseTrie>)->Unit(ms);
    register_solves<SparseTrie>("BM_SolveSparseBoard/", boards);
    RegisterBenchmark("BM_EndToEndSparse/" + e2e.name, BM_EndToEnd<SparseTrie>, e2e)->Unit(ms);
    RegisterBenchmark("BM_Footprint/sparse", BM_Footprint<SparseTrie>)->Unit(ms)->Iterations(1);

    // Linear solver -- no trie, so no load/insert/serialize counterparts.
    for (const Board& b : boards) {
        RegisterBenchmark("BM_LinearSolve/" + b.name, BM_LinearSolve, b)->Unit(us);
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
    benchmark::RunSpecifiedBenchmarks();
    benchmark::Shutdown();
    return 0;
}
