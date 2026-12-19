"""
Operator-operator Algoritma Genetika.

Kromosom = matriks (karyawan x hari) berisi kode shift 0..3
           (0 = libur, 1 = pagi, 2 = siang, 3 = malam).
Gen      = satu sel pada matriks (shift seorang karyawan pada satu hari).

Operator yang tersedia:
  - create_random_chromosome / initialize_population : inisialisasi populasi
  - tournament_selection                              : seleksi orang tua
  - uniform_crossover                                 : persilangan
  - random_reset_mutation                             : mutasi
  - select_elites                                     : elitism
"""
from __future__ import annotations

import numpy as np

from simulation.scheduler import Problem
from simulation.validation import repair_schedule

from .fitness import FitnessResult


# --------------------------------------------------------------------------
# Inisialisasi populasi
# --------------------------------------------------------------------------
def create_random_chromosome(problem: Problem, rng: np.random.Generator) -> np.ndarray:
    """Membuat satu kromosom acak.

    Peluang sebuah sel berisi shift (bukan libur) disesuaikan dengan rasio
    kebutuhan / jumlah sel, supaya kromosom awal tidak terlalu jauh dari kebutuhan.
    Setelah itu kromosom diperbaiki (repair) oleh pemanggil.
    """
    total_cells = problem.n_emp * problem.n_days
    p_work = min(1.0, problem.required.sum() * problem.n_days / total_cells)
    weights = problem.required / problem.required.sum()
    works = rng.random((problem.n_emp, problem.n_days)) < p_work
    shifts = rng.choice(np.arange(1, problem.n_shifts + 1), size=(problem.n_emp, problem.n_days), p=weights)
    chromosome = np.where(works, shifts, 0).astype(np.int8)
    chromosome[~problem.available] = 0
    return chromosome


def initialize_population(problem: Problem, size: int, rng: np.random.Generator) -> list[np.ndarray]:
    """Membuat populasi awal: kromosom acak yang langsung diperbaiki agar sah."""
    return [repair_schedule(create_random_chromosome(problem, rng), problem, rng) for _ in range(size)]


# --------------------------------------------------------------------------
# Seleksi
# --------------------------------------------------------------------------
def tournament_selection(population: list[np.ndarray], results: list[FitnessResult],
                         tournament_size: int, rng: np.random.Generator) -> np.ndarray:
    """Tournament Selection.

    Ambil `tournament_size` individu secara acak, kembalikan yang terbaik.
    "Terbaik" = pelanggaran hard paling sedikit, lalu penalti soft paling kecil.
    """
    k = min(tournament_size, len(population))
    contestants = rng.choice(len(population), size=k, replace=False)
    winner = min(contestants, key=lambda i: results[i].sort_key)
    return population[int(winner)]


# --------------------------------------------------------------------------
# Crossover
# --------------------------------------------------------------------------
def uniform_crossover(parent1: np.ndarray, parent2: np.ndarray,
                      rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Uniform Crossover.

    Untuk setiap gen (sel) dilempar "koin": bila True, anak 1 mewarisi gen dari
    orang tua 1 dan anak 2 dari orang tua 2; bila False sebaliknya.
    """
    mask = rng.random(parent1.shape) < 0.5
    child1 = np.where(mask, parent1, parent2)
    child2 = np.where(mask, parent2, parent1)
    return child1.astype(np.int8), child2.astype(np.int8)


# --------------------------------------------------------------------------
# Mutasi
# --------------------------------------------------------------------------
def random_reset_mutation(chromosome: np.ndarray, mutation_rate: float, problem: Problem,
                          rng: np.random.Generator) -> np.ndarray:
    """Random Reset Mutation.

    Setiap gen berpeluang `mutation_rate` untuk DIATUR ULANG ke nilai acak 0..3
    (libur / pagi / siang / malam).
    """
    mutated = chromosome.copy()
    mask = rng.random(mutated.shape) < mutation_rate
    mutated[mask] = rng.integers(0, problem.n_shifts + 1, size=int(mask.sum()))
    return mutated


# --------------------------------------------------------------------------
# Elitism
# --------------------------------------------------------------------------
def select_elites(population: list[np.ndarray], results: list[FitnessResult],
                  n_elite: int) -> list[np.ndarray]:
    """Elitism: mengembalikan salinan `n_elite` individu terbaik (diteruskan tanpa diubah)."""
    order = sorted(range(len(population)), key=lambda i: results[i].sort_key)
    return [population[i].copy() for i in order[:n_elite]]
