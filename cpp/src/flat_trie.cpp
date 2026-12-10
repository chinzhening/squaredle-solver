#include "flat_trie.h"

#include <cstring>
#include <stdexcept>

FlatTrie::FlatTrie() {
    nodes_.push_back(Node());  // root at index 0
}

void FlatTrie::insert(const std::string& word) {
    std::uint32_t current = 0;
    for (char ch : word) {
        if (ch < 'A' || ch > 'Z') continue;  // skip invalid chars if any

        const auto idx = static_cast<std::size_t>(ch - 'A');
        if (nodes_[current].children[idx] == kNull) {
            nodes_.push_back(Node());
            nodes_[current].children[idx] = static_cast<std::uint32_t>(nodes_.size() - 1);
        }
        current = nodes_[current].children[idx];
    }
    nodes_[current].isEnd = true;
}

FlatTrie FlatTrie::from_words(const std::vector<std::string>& words) {
    FlatTrie trie;
    for (const auto& word : words) {
        trie.insert(word);
    }
    return trie;
}

std::vector<std::uint8_t> FlatTrie::serialize() const {
    const auto count = static_cast<std::uint32_t>(nodes_.size());

    std::vector<std::uint8_t> out(sizeof(count) + static_cast<std::size_t>(count) * sizeof(Node));
    std::memcpy(out.data(), &count, sizeof(count));
    std::memcpy(out.data() + sizeof(count), nodes_.data(),
                static_cast<std::size_t>(count) * sizeof(Node));
    return out;
}

FlatTrie FlatTrie::deserialize(const std::vector<std::uint8_t>& data) {
    if (data.size() < sizeof(std::uint32_t)) {
        throw std::runtime_error("FlatTrie::deserialize: truncated header");
    }

    std::uint32_t count;
    std::memcpy(&count, data.data(), sizeof(count));

    const std::size_t expected =
        sizeof(count) + static_cast<std::size_t>(count) * sizeof(FlatTrie::Node);
    if (data.size() != expected) {
        throw std::runtime_error("FlatTrie::deserialize: size mismatch");
    }

    FlatTrie trie;
    trie.nodes_.resize(count);
    std::memcpy(trie.nodes_.data(), data.data() + sizeof(count),
                static_cast<std::size_t>(count) * sizeof(Node));
    return trie;
}
