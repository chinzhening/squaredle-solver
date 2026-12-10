#pragma once

#include <string>
#include <unordered_set>
#include <vector>

/**
 * @brief Finds the board's words by checking each dictionary word in turn.
 *
 * No trie: each word is first filtered by letter counts against the board,
 * then searched for as a path. Cost scales with the word list, not with the
 * board's path space, so it can beat the trie solver once build time counts.
 *
 * @param words Uppercase words, as read_words_from_files() returns them.
 * @param letters Board letters row by row, '_' for a blank cell.
 * @param size Board side length.
 */
std::unordered_set<std::string> linear_solve(const std::vector<std::string>& words,
                                             const std::string& letters, int size);