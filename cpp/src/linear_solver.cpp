#include "linear_solver.h"

#include <array>
#include <bitset>
#include <cstdint>

#include "solver.h"

namespace {

using Counts = std::array<std::uint8_t, 26>;

/** Does word[i..] continue as a path starting at `cell`? */
bool path_from(const std::string& word, std::size_t i, int cell, const std::string& letters,
               int size, std::bitset<kMaxCells>& visited) {
    if (letters[cell] != word[i]) return false;
    if (i + 1 == word.size()) return true;

    visited[cell] = true;
    const int x = cell / size, y = cell % size;
    for (int dx = -1; dx <= 1; ++dx) {
        for (int dy = -1; dy <= 1; ++dy) {
            const int nx = x + dx, ny = y + dy;
            if ((dx == 0 && dy == 0) || nx < 0 || nx >= size || ny < 0 || ny >= size) continue;
            const int next = nx * size + ny;
            if (!visited[next] && path_from(word, i + 1, next, letters, size, visited)) {
                visited[cell] = false;
                return true;
            }
        }
    }
    visited[cell] = false;
    return false;
}

}  // namespace

std::unordered_set<std::string> linear_solve(const std::vector<std::string>& words,
                                             const std::string& letters, int size) {
    Counts board{};
    for (const char c : letters) {
        if (c >= 'A' && c <= 'Z') ++board[c - 'A'];
    }

    std::unordered_set<std::string> found;
    std::bitset<kMaxCells> visited;

    for (const auto& word : words) {
        if (word.size() < 4 || word.size() > letters.size()) continue;

        // Letter-count filter: bail on the first letter the board runs out of.
        Counts need{};
        bool fits = true;
        for (const char c : word) {
            if (c < 'A' || c > 'Z' || ++need[c - 'A'] > board[c - 'A']) {
                fits = false;
                break;
            }
        }
        if (!fits) continue;

        for (int cell = 0; cell < size * size; ++cell) {
            if (path_from(word, 0, cell, letters, size, visited)) {
                found.insert(word);
                break;
            }
        }
    }
    return found;
}