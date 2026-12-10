#include "wordlist.h"

#include <array>
#include <cstdlib>
#include <filesystem>
#include <fstream>

// CMake fallback
#ifndef DATA_DIR
#define DATA_DIR "data/wordlists"
#endif

namespace {

constexpr std::array WORD_LIST_FILES{"NWL2023.txt", "long_words.txt"};

std::filesystem::path word_list_dir() {
    if (const char* env = std::getenv("SQUAREDLE_WORDLIST_DIR"); env && *env) return env;
    return DATA_DIR;
}

}  // namespace

std::vector<std::string> read_words_from_files() {
    const auto dir = word_list_dir();
    std::vector<std::string> words;

    // Reserve up front from file size (~1 word per 6 bytes, incl. newline) so
    // push_back doesn't repeatedly reallocate/move the ~197k-word vector --
    // that churn would otherwise get counted as "reading" time.
    size_t estimatedWords = 0;
    for (const char* name : WORD_LIST_FILES) {
        const auto path = dir / name;
        std::ifstream file(path, std::ios::ate | std::ios::binary);
        if (file) {
            estimatedWords += static_cast<size_t>(file.tellg()) / 6;
        }
    }
    words.reserve(estimatedWords);

    for (const char* name : WORD_LIST_FILES) {
        const auto path = dir / name;
        std::ifstream file(path);
        if (!file) {
            throw std::runtime_error("Failed to open word list file: " + path.string() +
                                     " (set SQUAREDLE_WORDLIST_DIR to override)");
        }

        std::string word;
        while (std::getline(file, word)) {
            if (word.size() > 3) {
                words.push_back(std::move(word));
            }
        }
    }

    return words;
}
