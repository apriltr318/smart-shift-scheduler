"""
Genetic Algorithm (Algoritma Genetika) untuk penjadwalan shift karyawan.

ALUR UMUM
---------
 1. Inisialisasi populasi (kromosom acak + repair)
 2. Hitung fitness tiap individu
 3. Ulangi sebanyak `generations`:
      a. Elitism     : salin individu terbaik ke generasi berikutnya
      b. Seleksi     : pilih dua orang tua dengan Tournament Selection
      c. Crossover   : Uniform Crossover (dengan peluang crossover_rate)
      d. Mutasi      : Random Reset Mutation (peluang mutation_rate per gen)
      e. Repair      : perbaiki pelanggaran aturan hasil crossover/mutasi
      f. Evaluasi    : hitung fitness anak
 4. Kembalikan individu terbaik dari generasi terakhir
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from simulation.scheduler import Problem
from simulation.validation import repair_schedule

from .fitness import FitnessResult, evaluate
from .operators import (initialize_population, random_reset_mutation, select_elites,
                        tournament_selection, uniform_crossover)


@dataclass
class GAParams:
    """Parameter Algoritma Genetika (nilai awal sesuai spesifikasi proyek)."""
    population_size: int = 50
    generations: int = 100
    crossover_rate: float = 0.8
    mutation_rate: float = 0.1
    elitism: int = 2
    tournament_size: int = 3
    seed: int | None = 42


@dataclass
class GAResult:
    best_schedule: np.ndarray
    best_fitness: FitnessResult
    history: list[dict] = field(default_factory=list)     # catatan per generasi (untuk grafik konvergensi)
    runtime: float = 0.0
    params: GAParams | None = None


def run_genetic_algorithm(problem: Problem, params: GAParams | None = None,
                          progress_callback: Callable[[int, int, FitnessResult], None] | None = None) -> GAResult:
    """Menjalankan Algoritma Genetika dan mengembalikan jadwal terbaik beserta riwayat konvergensinya."""
    params = params or GAParams()
    if params.population_size < 2:
        raise ValueError("Ukuran populasi minimal 2.")
    if not 0 <= params.elitism < params.population_size:
        raise ValueError("Jumlah elitism harus 0 <= elitism < ukuran populasi.")

    rng = np.random.default_rng(params.seed)
    start = time.perf_counter()

    # 1-2. Populasi awal dan fitness-nya
    population = initialize_population(problem, params.population_size, rng)
    results = [evaluate(ind, problem) for ind in population]
    history: list[dict] = []

    def record(generation: int):
        best = min(results, key=lambda r: r.sort_key)
        history.append({
            "generation": generation,
            "best_fitness": best.fitness,
            "mean_fitness": float(np.mean([r.fitness for r in results])),
            "best_penalty": best.total_penalty,
            "best_hard": best.hard_violations,
            "best_soft": best.soft_penalty,
        })
        if progress_callback:
            progress_callback(generation, params.generations, best)

    record(0)

    # 3. Siklus evolusi
    for generation in range(1, params.generations + 1):
        # a. Elitism: individu terbaik langsung lolos tanpa diubah
        next_population = select_elites(population, results, params.elitism)
        next_results = [evaluate(ind, problem) for ind in next_population]

        while len(next_population) < params.population_size:
            # b. Seleksi orang tua
            parent1 = tournament_selection(population, results, params.tournament_size, rng)
            parent2 = tournament_selection(population, results, params.tournament_size, rng)

            # c. Crossover (atau salin orang tua bila tidak terjadi crossover)
            if rng.random() < params.crossover_rate:
                child1, child2 = uniform_crossover(parent1, parent2, rng)
            else:
                child1, child2 = parent1.copy(), parent2.copy()

            for child in (child1, child2):
                if len(next_population) >= params.population_size:
                    break
                # d. Mutasi, e. Repair, f. Evaluasi
                child = random_reset_mutation(child, params.mutation_rate, problem, rng)
                child = repair_schedule(child, problem, rng)
                next_population.append(child)
                next_results.append(evaluate(child, problem))

        population, results = next_population, next_results
        record(generation)

    # 4. Individu terbaik
    best_index = min(range(len(population)), key=lambda i: results[i].sort_key)
    return GAResult(
        best_schedule=population[best_index].copy(),
        best_fitness=results[best_index],
        history=history,
        runtime=time.perf_counter() - start,
        params=params,
    )
