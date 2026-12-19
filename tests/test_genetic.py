"""Pengujian operator genetika dan Genetic Algorithm."""
import numpy as np
import pytest

from algorithms.fitness import FitnessResult, evaluate, is_better
from algorithms.genetic_algorithm import GAParams, run_genetic_algorithm
from algorithms.operators import (create_random_chromosome, initialize_population, random_reset_mutation,
                                  select_elites, tournament_selection, uniform_crossover)
from simulation.scheduler import default_problem
from simulation.validation import count_hard_violations


@pytest.fixture(scope="module")
def problem():
    return default_problem()


def fake_result(hard, soft):
    return FitnessResult(hard, {}, soft, {}, hard * 1000 + soft, 1 / (1 + hard * 1000 + soft), (hard, soft))


# ------------------------------------------------------------------ operator
def test_random_chromosome_shape_and_range(problem):
    c = create_random_chromosome(problem, np.random.default_rng(0))
    assert c.shape == (15, 7)
    assert c.min() >= 0 and c.max() <= 3
    assert (c[~problem.available] == 0).all()


def test_initial_population_is_repaired(problem):
    pop = initialize_population(problem, 10, np.random.default_rng(0))
    assert len(pop) == 10
    assert all(sum(count_hard_violations(ind, problem).values()) == 0 for ind in pop)


def test_uniform_crossover_genes_come_from_parents(problem):
    rng = np.random.default_rng(1)
    p1 = np.full((15, 7), 1, dtype=np.int8)
    p2 = np.full((15, 7), 2, dtype=np.int8)
    c1, c2 = uniform_crossover(p1, p2, rng)
    assert set(np.unique(c1)) <= {1, 2} and set(np.unique(c2)) <= {1, 2}
    assert ((c1 == 1) | (c1 == 2)).all()
    assert np.array_equal(c1 == 1, c2 == 2)    # kedua anak saling melengkapi
    assert 0 < (c1 == 1).sum() < c1.size       # pewarisan bercampur


def test_mutation_rate_zero_changes_nothing_and_input_is_kept(problem):
    c = create_random_chromosome(problem, np.random.default_rng(2))
    before = c.copy()
    out = random_reset_mutation(c, 0.0, problem, np.random.default_rng(2))
    assert np.array_equal(out, before) and np.array_equal(c, before)


def test_mutation_keeps_values_in_range_and_changes_genes(problem):
    c = np.zeros((15, 7), dtype=np.int8)
    out = random_reset_mutation(c, 1.0, problem, np.random.default_rng(3))
    assert out.min() >= 0 and out.max() <= 3
    assert (out != c).any()


def test_tournament_selection_prefers_better_individual(problem):
    pop = [np.full((15, 7), i, dtype=np.int8) for i in range(5)]
    results = [fake_result(0, 50), fake_result(0, 40), fake_result(0, 10), fake_result(2, 0), fake_result(0, 30)]
    rng = np.random.default_rng(0)
    # turnamen seukuran populasi -> pasti memilih yang terbaik (indeks 2)
    assert (tournament_selection(pop, results, 5, rng) == 2).all()


def test_select_elites_returns_best_copies(problem):
    pop = [np.full((15, 7), i, dtype=np.int8) for i in range(4)]
    results = [fake_result(0, 9), fake_result(0, 1), fake_result(1, 0), fake_result(0, 5)]
    elites = select_elites(pop, results, 2)
    assert (elites[0] == 1).all() and (elites[1] == 3).all()
    elites[0][:] = 99
    assert (pop[1] == 1).all()                 # salinan, bukan referensi


# ------------------------------------------------- fitness: hard > soft
def test_hard_constraint_always_beats_soft_penalty():
    clean_but_ugly = fake_result(0, 5000.0)
    violating_but_pretty = fake_result(1, 0.0)
    assert is_better(clean_but_ugly, violating_but_pretty)
    assert not is_better(violating_but_pretty, clean_but_ugly)


def test_fitness_penalizes_violation(problem):
    rng = np.random.default_rng(0)
    good = initialize_population(problem, 1, rng)[0]
    bad = good.copy()
    bad[bad > 0] = 0                           # semua kebutuhan tak terpenuhi
    assert is_better(evaluate(good, problem), evaluate(bad, problem))
    assert evaluate(good, problem).fitness > evaluate(bad, problem).fitness


# --------------------------------------------------------------- algoritma
def test_ga_small_run_is_valid_and_improves(problem):
    params = GAParams(population_size=20, generations=15, seed=11)
    result = run_genetic_algorithm(problem, params)
    assert result.best_schedule.shape == (15, 7)
    assert len(result.history) == 16           # generasi 0..15
    assert result.best_fitness.hard_violations == 0
    assert sum(count_hard_violations(result.best_schedule, problem).values()) == 0
    penalties = [h["best_penalty"] for h in result.history]
    assert all(b <= a + 1e-9 for a, b in zip(penalties, penalties[1:]))   # elitism: tidak pernah memburuk
    assert penalties[-1] < penalties[0]


def test_ga_is_reproducible_with_same_seed(problem):
    params = GAParams(population_size=10, generations=5, seed=99)
    a = run_genetic_algorithm(problem, params).best_schedule
    b = run_genetic_algorithm(problem, params).best_schedule
    assert np.array_equal(a, b)


def test_ga_progress_callback_is_called(problem):
    calls = []
    run_genetic_algorithm(problem, GAParams(population_size=6, generations=3, seed=1),
                          progress_callback=lambda g, total, best: calls.append((g, total)))
    assert calls[0] == (0, 3) and calls[-1] == (3, 3)


def test_ga_rejects_invalid_parameters(problem):
    with pytest.raises(ValueError):
        run_genetic_algorithm(problem, GAParams(population_size=5, elitism=5))
    with pytest.raises(ValueError):
        run_genetic_algorithm(problem, GAParams(population_size=1))


def test_ga_default_parameters_produce_valid_schedule(problem):
    """Parameter awal spesifikasi: populasi 50, 100 generasi, crossover 0.8, mutasi 0.1, elitism 2."""
    params = GAParams()
    assert (params.population_size, params.generations, params.crossover_rate,
            params.mutation_rate, params.elitism) == (50, 100, 0.8, 0.1, 2)
    result = run_genetic_algorithm(problem, params)
    assert sum(count_hard_violations(result.best_schedule, problem).values()) == 0
