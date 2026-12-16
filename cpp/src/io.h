/**
 * @file io.h
 * @brief Disk I/O: word lists and trie artifacts constructed from them.
 */

#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

#include "sparse_trie.h"

/**
 * @brief Reads words from the predefined word list files.
 *
 * @return All words (> 3 chars) from the wordlist files in file order.
 *
 * @throws std::runtime_error If any wordlist file cannot be opened.
 */
std::vector<std::string> read_words_from_files();

/**
 * @brief FNV-1a 64 over the word lists.
 *
 * Stored in trie artifact header as word list provenance.
 */
std::uint64_t wordlist_hash(const std::vector<std::string>& words);

/**
 * @brief Writes a trie artifact: <32-byte header> followed by a serialized trie payload.
 *
 * The header holds the magic, format version, trie type, the word list hash
 * and a checksum of the payload.
 *
 * @param hash Hash of the lists the trie was built from.
 * @throws std::runtime_error if the file cannot be written.
 */
void save_trie(const std::filesystem::path& path, const SparseTrie& trie, std::uint64_t hash);

/**
 * @brief Loads a trie artifact written by save_trie().
 *
 * Checks the magic, format version, trie type and payload checksum.
 * Wordlist hash is not checked as the lists are not present where the
 * artifact is used.
 *
 * @throws std::runtime_error if the file is missing, truncated, corrupt or was written by an
 * incompatible build.
 */
SparseTrie load_trie(const std::filesystem::path& path);

/**
 * @brief Where the trie artifact lives: SQUAREDLE_TRIE_PATH if set and not
 * empty, otherwise the path CMake compiles in (words.trie beside the binary).
 */
std::filesystem::path trie_path();

/**
 * @brief The trie to solve with: the artifact at trie_path() if it loads,
 * otherwise one built from the word lists.
 *
 * Falls back to the word lists with a warning on stderr.
 *
 * @throws std::runtime_error if the artifact cannot be loaded and the word lists cannot be read
 * either.
 */
SparseTrie load_trie_or_build();