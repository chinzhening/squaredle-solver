#include "sparse_trie.h"

#include <algorithm>
#include <bit>
#include <cstring>
#include <iterator>
#include <stdexcept>

namespace {

struct Range {
    std::uint32_t lo;
    std::uint32_t hi;
    std::uint32_t depth;
};

}  // namespace

SparseTrie SparseTrie::from_words(const std::vector<std::string>& words) {
    // words are sorted and deduplicated, each nodes words are one continguous
    // range in the memory layout.
    std::vector<std::string> sorted;
    sorted.reserve(words.size());
    std::copy_if(words.begin(), words.end(), std::back_inserter(sorted),
                 [](const std::string& word) {
                     return std::all_of(word.begin(), word.end(),
                                        [](char c) { return c >= 'A' && c <= 'Z'; });
                 });
    std::sort(sorted.begin(), sorted.end());
    sorted.erase(std::unique(sorted.begin(), sorted.end()), sorted.end());

    // pop ranges in the order they are queued (BFS) so each node's children are
    // appended contiguously and in letter order.
    std::vector<Range> queue;
    queue.push_back({0, static_cast<std::uint32_t>(sorted.size()), 0});

    std::vector<Node> out;

    for (std::size_t i = 0; i < queue.size(); ++i) {
        auto [lo, hi, depth] = queue[i];
        Node node;
        node.first_child = static_cast<std::uint32_t>(queue.size());

        if (lo < hi && sorted[lo].size() == depth) {
            node.mask |= kTerminal;
            ++lo;
        }

        while (lo < hi) {
            const char c = sorted[lo][depth];
            std::uint32_t end = lo + 1;
            while (end < hi && sorted[end][depth] == c) ++end;

            node.mask |= 1u << (c - 'A');
            queue.push_back({lo, end, depth + 1});
            lo = end;
        }
        out.push_back(node);
    }

    return SparseTrie(std::move(out));
}

std::vector<std::uint8_t> SparseTrie::serialize() const {
    const auto count = static_cast<std::uint32_t>(nodes_.size());
    const std::size_t body = static_cast<std::size_t>(count) * sizeof(Node);

    std::vector<std::uint8_t> out(sizeof(count) + body);
    std::memcpy(out.data(), &count, sizeof(count));
    std::memcpy(out.data() + sizeof(count), nodes_.data(), body);
    return out;
}

SparseTrie SparseTrie::deserialize(const std::vector<std::uint8_t>& data) {
    if (data.size() < sizeof(std::uint32_t)) {
        throw std::runtime_error("SparseTrie::deserialize: truncated header");
    }

    std::uint32_t count;
    std::memcpy(&count, data.data(), sizeof(count));

    const std::size_t body = static_cast<std::size_t>(count) * sizeof(Node);
    if (count == 0 || data.size() != sizeof(count) + body) {
        throw std::runtime_error("SparseTrie::deserialize: size mismatch");
    }

    std::vector<Node> nodes(count);
    std::memcpy(nodes.data(), data.data() + sizeof(count), body);

    constexpr std::uint32_t kLetters = (1u << 26) - 1;
    for (const Node& n : nodes) {
        if (n.mask & ~(kLetters | kTerminal)) {
            throw std::runtime_error("SparseTrie::deserialize: invalid mask");
        }
        const auto children = static_cast<std::uint32_t>(std::popcount(n.mask & kLetters));
        if (children != 0 &&
            (n.first_child == 0 || static_cast<std::uint64_t>(n.first_child) + children > count)) {
            throw std::runtime_error("SparseTrie::deserialize: child index out of range");
        }
    }

    return SparseTrie(std::move(nodes));
}