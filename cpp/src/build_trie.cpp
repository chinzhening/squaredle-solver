/**
 * @file build_trie.cpp
 * @brief Reads the word lists and writes the trie artifact that main loads.
 *
 * Usage: build_trie <output-path>
 */

#include <cstdint>
#include <exception>
#include <iostream>

#include "io.h"
#include "sparse_trie.h"

int main(int argc, char* argv[]) {
    if (argc != 2) {
        std::cerr << "Usage: " << argv[0] << " <output-path>\n";
        return 1;
    }

    try {
        const auto words = read_words_from_files();
        const std::uint64_t hash = wordlist_hash(words);
        const SparseTrie trie = SparseTrie::from_words(words);

        save_trie(argv[1], trie, hash);

        std::cout << "words " << words.size() << "\n"
                  << "nodes " << trie.nodeCount() << "\n"
                  << "hash  " << std::hex << hash << "\n";
    } catch (const std::exception& e) {
        std::cerr << "build_trie: " << e.what() << "\n";
        return 1;
    }
    return 0;
}