#include "io.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <system_error>
#include <type_traits>
#include <vector>

// CMake fallback for data dir
#ifndef DATA_DIR
#define DATA_DIR "data/wordlists"
#endif

#ifndef TRIE_PATH
#define TRIE_PATH "words.trie"
#endif

namespace {
constexpr char kMagic[8] = {'\x89', 'S', 'Q', 'T', 'R', '\r', '\n', '\x1a'};

enum class TrieType : std::uint16_t {
    Pointer = 1,
    Flat = 2,
    Sparse = 3,
};

// 32-byte header for trie artifact binary
struct Header {
    char magic[8];
    std::uint16_t version;
    TrieType type;
    std::uint32_t reserved;
    std::uint64_t wordlist_hash;
    std::uint64_t checksum;
};
static_assert(sizeof(Header) == 32 && std::is_trivially_copyable_v<Header>,
              "Header is written as raw bytes and must have no padding");

// Multiply-xorshift over word-sized chunks.
std::uint64_t checksum(const std::uint8_t* data, std::size_t size) {
    constexpr std::uint64_t kMul = 0xFF51AFD7ED558CCDULL;
    std::uint64_t h = 0x9E3779B97F4A7C15ULL ^ size;
    auto mix = [&h](std::uint64_t w) {
        h = (h ^ w) * kMul;
        h ^= h >> 32;
    };

    std::size_t i = 0;
    for (; i + 8 <= size; i += 8) {
        std::uint64_t w;
        std::memcpy(&w, data + i, 8);
        mix(w);
    }
    if (i < size) {  // the payload is 4 mod 8 bytes, so there is always a tail
        std::uint64_t w = 0;
        std::memcpy(&w, data + i, size - i);
        mix(w);
    }
    h ^= h >> 29;
    h *= 0xC4CEB9FE1A85EC53ULL;
    return h ^ (h >> 32);
}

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

// FNV-1a 64 hash for wordlist.
std::uint64_t wordlist_hash(const std::vector<std::string>& words) {
    std::uint64_t h = 0xcbf29ce484222325ULL;
    auto mix = [&h](unsigned char c) {
        h ^= c;
        h *= 0x100000001b3ULL;
    };
    for (const auto& word : words) {
        for (const char c : word) mix(static_cast<unsigned char>(c));
        mix('\n');
    }
    return h;
}

// Saves a trie to a file. A 32-byte header followed by a serialized trie payload is first written
// to a temporary file `path.tmp` and then renamed as `path`.
void save_trie(const std::filesystem::path& path, const SparseTrie& trie, std::uint64_t hash) {
    const std::vector<std::uint8_t> payload = trie.serialize();

    Header header{};
    std::memcpy(header.magic, kMagic, sizeof(kMagic));
    header.version = SparseTrie::kFormatVersion;
    header.type = TrieType::Sparse;
    header.wordlist_hash = hash;
    header.checksum = checksum(payload.data(), payload.size());

    std::filesystem::path tmp = path;
    tmp += ".tmp";
    {
        std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
        out.write(reinterpret_cast<const char*>(&header), sizeof(header));
        out.write(reinterpret_cast<const char*>(payload.data()),
                  static_cast<std::streamsize>(payload.size()));
        out.close();
        if (!out) {
            std::error_code ignored;
            std::filesystem::remove(tmp, ignored);
            throw std::runtime_error("Failed to write trie artifact: " + tmp.string());
        }
    }
    std::filesystem::rename(tmp, path);
}

SparseTrie load_trie(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
        throw std::runtime_error("Failed to open trie artifact: " + path.string());
    }

    // tellg() is -1 on failure, which the size check below also rejects.
    const std::streamoff size = in.tellg();
    if (size < static_cast<std::streamoff>(sizeof(Header))) {
        throw std::runtime_error("Trie artifact truncated: " + path.string());
    }

    std::vector<std::uint8_t> bytes(static_cast<std::size_t>(size));
    in.seekg(0);
    in.read(reinterpret_cast<char*>(bytes.data()), size);
    if (!in) {
        throw std::runtime_error("Failed to read trie artifact: " + path.string());
    }

    Header header;
    std::memcpy(&header, bytes.data(), sizeof(header));

    if (std::memcmp(header.magic, kMagic, sizeof(kMagic)) != 0) {
        throw std::runtime_error("Not a trie artifact: " + path.string());
    }
    if (header.version != SparseTrie::kFormatVersion) {
        throw std::runtime_error("Trie artifact version " + std::to_string(header.version) +
                                 " does not match this build's " +
                                 std::to_string(SparseTrie::kFormatVersion) + ": " + path.string());
    }
    if (header.type != TrieType::Sparse) {
        throw std::runtime_error("Unsupported trie type " +
                                 std::to_string(static_cast<unsigned>(header.type)) + ": " +
                                 path.string());
    }

    const std::uint8_t* payload_data = bytes.data() + sizeof(Header);
    const std::size_t payload_size = bytes.size() - sizeof(Header);
    if (checksum(payload_data, payload_size) != header.checksum) {
        throw std::runtime_error("Trie artifact checksum mismatch (corrupt or truncated): " +
                                 path.string());
    }

    const std::vector<std::uint8_t> payload(payload_data, payload_data + payload_size);
    return SparseTrie::deserialize(payload);
}

std::filesystem::path trie_path() {
    if (const char* env = std::getenv("SQUAREDLE_TRIE_PATH"); env && *env) return env;
    return TRIE_PATH;
}

SparseTrie load_trie_or_build() {
    const auto path = trie_path();
    try {
        return load_trie(path);
    } catch (const std::exception& artifact_error) {
        std::vector<std::string> words;
        try {
            words = read_words_from_files();
        } catch (const std::exception& wordlist_error) {
            throw std::runtime_error(std::string(artifact_error.what()) + "; and " +
                                     wordlist_error.what());
        }
        std::cerr << "warning: " << artifact_error.what() << "; building from word lists\n";
        return SparseTrie::from_words(words);
    }
}