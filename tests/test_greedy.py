"""Pengujian Greedy Algorithm."""
import numpy as np
import pytest

from algorithms.fitness import evaluate, schedule_metrics
from algorithms.greedy_algorithm import run_greedy_algorithm
from simulation.scheduler import build_problem, default_problem
from simulation.validation import count_hard_violations


@pytest.fixture(scope="module")
def problem():
    return default_problem()


def test_greedy_output_shape_and_values(problem):
    result = run_greedy_algorithm(problem)
    s = result.best_schedule
    assert s.shape == (problem.n_emp, problem.n_days)
    assert set(np.unique(s)).issubset({0, 1, 2, 3})
    assert result.runtime >= 0


def test_greedy_is_valid_on_default_dataset(problem):
    """Pada dataset contoh seluruh hard constraint harus terpenuhi."""
    result = run_greedy_algorithm(problem)
    assert count_hard_violations(result.best_schedule, problem) == {
        "invalid_value": 0, "shortage": 0, "surplus": 0, "unavailable": 0,
        "overtime": 0, "rest": 0, "night_to_morning": 0}
    assert schedule_metrics(result.best_schedule, problem)["coverage_pct"] == 100.0


def test_greedy_is_deterministic(problem):
    a = run_greedy_algorithm(problem).best_schedule
    b = run_greedy_algorithm(problem).best_schedule
    assert np.array_equal(a, b)


def test_greedy_uses_same_objective_as_ga(problem):
    result = run_greedy_algorithm(problem)
    again = evaluate(result.best_schedule, problem)
    assert result.best_fitness.total_penalty == pytest.approx(again.total_penalty)
    assert 0 < result.best_fitness.fitness <= 1


def test_greedy_never_breaks_rules_even_when_data_is_insufficient(problem):
    """Bila kapasitas tak cukup, Greedy boleh kekurangan orang, tetapi tidak boleh melanggar aturan lain."""
    cfg = problem.config.copy()
    cfg.max_weekly_hours = 40
    p = build_problem(problem.employees, cfg)
    c = count_hard_violations(run_greedy_algorithm(p).best_schedule, p)
    assert c["shortage"] > 0
    assert c["unavailable"] == c["overtime"] == c["rest"] == c["night_to_morning"] == c["surplus"] == 0


def test_greedy_respects_changed_requirements(problem):
    cfg = problem.config.copy()
    cfg.shifts[0].required = 4                 # kebutuhan pagi diturunkan dari 5 menjadi 4
    p = build_problem(problem.employees, cfg)
    s = run_greedy_algorithm(p).best_schedule
    assert ((s == 1).sum(axis=0) == 4).all()
