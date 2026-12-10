#pragma once
#include <bit>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

/**
 * @brief Bitmap trie: 8 bytes per node, children found by popcount.
 *
 * Nodes are stored breadth-first, so a node's children are contiguous and
 * sorted by letter. `mask` records which letters have a child; the child for
 * letter c is at first_child + popcount(mask bits below c). Node 0 is the
 * root.
 */
class SparseTrie {
   public:
    static constexpr std::uint32_t kNull = std::numeric_limits<std::uint32_t>::max();
    static constexpr std::uint32_t kTerminal = 1u << 31;

    struct Node {
        // Index of the first child; unused if mask has none.
        std::uint32_t first_child = 0;
        // Bits 0-25: children by letter. Bit 31: terminal.
        std::uint32_t mask = 0;
    };

    /**
     * @brief Builds the trie from a sorted list of words.
     */
    static SparseTrie from_words(const std::vector<std::string>& words);

    /** @brief Direct access to the node array, for the CharAutomaton adapter. */
    const std::vector<Node>& nodes() const { return nodes_; }

    /** @brief Counts the nodes in the trie */
    std::size_t nodeCount() const { return nodes_.size(); }

   private:
    explicit SparseTrie(std::vector<Node> nodes) : nodes_(std::move(nodes)) {}

    std::vector<Node> nodes_;
};

/**
 * @brief Adapter class to make SparseTrie conform to the CharAutomaton concept.
 */
struct SparseTrieAutomaton {
    using State = std::uint32_t;
    const SparseTrie& trie;

    SparseTrieAutomaton(const SparseTrie& t) : trie(t) {}

    State root() const { return 0; }
    State transition(State s, char c) const {
        if (s == SparseTrie::kNull || c < 'A' || c > 'Z') return SparseTrie::kNull;
        const SparseTrie::Node& n = trie.nodes()[s];
        const std::uint32_t bit = 1u << (c - 'A');
        if (!(n.mask & bit)) return SparseTrie::kNull;
        return n.first_child + static_cast<State>(std::popcount(n.mask & (bit - 1)));
    }
    bool valid(State s) const { return s != SparseTrie::kNull; }
    bool terminal(State s) const {
        return s != SparseTrie::kNull && (trie.nodes()[s].mask & SparseTrie::kTerminal);
    }
};