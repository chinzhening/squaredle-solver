#include "sparse_trie.h"

#include <algorithm>
#include <iterator>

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