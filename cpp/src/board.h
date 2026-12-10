#pragma once

/**
 * @file board.h
 * @brief Limits shared by every solver and the CLI.
 */

/** Largest supported board side; solvers size their visited sets from this. */
inline constexpr int kMaxBoardSize = 10;

/** Cells on the largest board: the width of a visited bitset. */
inline constexpr int kMaxCells = kMaxBoardSize * kMaxBoardSize;