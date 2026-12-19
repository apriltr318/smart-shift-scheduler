"""Pengujian validasi hard constraint, repair, dan pemeriksaan kapasitas."""
import numpy as np
import pytest

from simulation.scheduler import (MALAM, PAGI, SIANG, ScheduleConfig, build_problem, default_problem,
                                  load_employees, load_shift_requirements, parse_days)
from simulation.validation import (check_capacity, count_hard_violations, repair_schedule,
                                   validate_schedule)


@pytest.fixture(scope="module")
def problem():
    return default_problem()


@pytest.fixture()
def valid_schedule(problem):
    """Jadwal sah hasil repair dari kromosom acak (seed tetap)."""
    rng = np.random.default_rng(7)
    return repair_schedule(rng.integers(0, 4, size=(problem.n_emp, problem.n_days)), problem, rng)


def empty(problem):
    return np.zeros((problem.n_emp, problem.n_days), dtype=np.int8)


# ---------------------------------------------------------------- data contoh
def test_default_dataset_matches_specification(problem):
    assert problem.n_emp == 15
    assert problem.n_days == 7
    assert problem.n_shifts == 3
    assert list(problem.required) == [5, 4, 3]
    assert [s.duration for s in problem.config.shifts] == [8.0, 8.0, 8.0]


def test_rest_gap_between_shifts(problem):
    gap = problem.rest_gap
    assert gap[MALAM, PAGI] == 0          # malam 23-07 lalu pagi 07-15: tanpa jeda
    assert gap[SIANG, PAGI] == 8
    assert gap[MALAM, SIANG] == 8
    assert gap[PAGI, SIANG] == 24


def test_parse_days():
    assert parse_days("Senin;Jumat") == [0, 4]
    assert parse_days("") == []
    assert parse_days("sabtu, minggu") == [5, 6]


def test_capacity_of_default_data_is_sufficient(problem):
    info = check_capacity(problem)
    assert info["required_shifts"] == 84
    assert info["capacity_shifts"] >= 84
    assert info["feasible_hint"]


def test_capacity_warns_when_weekly_hours_too_low(problem):
    cfg = problem.config.copy()
    cfg.max_weekly_hours = 40            # 15 karyawan x 5 shift = 75 < 84 shift yang dibutuhkan
    info = check_capacity(build_problem(problem.employees, cfg))
    assert not info["feasible_hint"]
    assert info["capacity_shifts"] < info["required_shifts"]
    assert info["messages"]


# ------------------------------------------------------- deteksi pelanggaran
def test_valid_schedule_has_no_violations(problem, valid_schedule):
    report = validate_schedule(valid_schedule, problem)
    assert report.is_valid, report.messages
    assert report.messages == []


def test_detects_shortage_and_surplus(problem, valid_schedule):
    s = valid_schedule.copy()
    e, d = np.argwhere(s > 0)[0]
    s[e, d] = 0
    c = count_hard_violations(s, problem)
    assert c["shortage"] == 1 and c["surplus"] == 0

    s2 = valid_schedule.copy()
    e2, d2 = np.argwhere(s2 == 0)[0]
    s2[e2, d2] = PAGI
    assert count_hard_violations(s2, problem)["surplus"] >= 1 or count_hard_violations(s2, problem)["unavailable"] >= 1


def test_detects_unavailable_assignment(problem):
    s = empty(problem)
    e, d = np.argwhere(~problem.available)[0]
    s[e, d] = PAGI
    assert count_hard_violations(s, problem)["unavailable"] == 1


def test_detects_night_followed_by_morning(problem):
    s = empty(problem)
    s[2, 0], s[2, 1] = MALAM, PAGI            # karyawan E03 tersedia di kedua hari
    c = count_hard_violations(s, problem)
    assert c["night_to_morning"] == 1
    assert c["rest"] == 0                      # tidak dihitung ganda


def test_detects_insufficient_rest(problem):
    s = empty(problem)
    s[2, 0], s[2, 1] = SIANG, PAGI             # jeda hanya 8 jam < 11 jam
    c = count_hard_violations(s, problem)
    assert c["rest"] == 1 and c["night_to_morning"] == 0


def test_rest_rule_follows_configuration(problem):
    cfg = problem.config.copy()
    cfg.min_rest_hours = 8                     # siang -> pagi (8 jam) sekarang diperbolehkan
    p8 = build_problem(problem.employees, cfg)
    s = empty(p8)
    s[2, 0], s[2, 1] = SIANG, PAGI
    assert count_hard_violations(s, p8)["rest"] == 0


def test_detects_overtime(problem):
    s = empty(problem)
    s[2, :] = PAGI                             # 7 hari x 8 jam = 56 jam > 48 jam
    assert count_hard_violations(s, problem)["overtime"] == 1


def test_detects_invalid_value(problem):
    s = empty(problem)
    s[0, 0] = 9
    assert count_hard_violations(s, problem)["invalid_value"] == 1


def test_report_messages_are_readable(problem):
    s = empty(problem)
    s[2, 0], s[2, 1] = MALAM, PAGI
    report = validate_schedule(s, problem)
    assert not report.is_valid
    assert any("Malam" in m and "Pagi" in m for m in report.messages)


# ------------------------------------------------------------------- repair
def test_repair_makes_random_chromosomes_valid(problem):
    rng = np.random.default_rng(123)
    for _ in range(30):
        raw = rng.integers(0, 4, size=(problem.n_emp, problem.n_days))
        fixed = repair_schedule(raw, problem, rng)
        assert count_hard_violations(fixed, problem) == {k: 0 for k in count_hard_violations(fixed, problem)}


def test_repair_does_not_modify_input(problem):
    raw = np.random.default_rng(5).integers(0, 4, size=(problem.n_emp, problem.n_days))
    before = raw.copy()
    repair_schedule(raw, problem, np.random.default_rng(5))
    assert np.array_equal(raw, before)


def test_repair_leaves_valid_schedule_unchanged(problem, valid_schedule):
    again = repair_schedule(valid_schedule, problem, np.random.default_rng(1))
    assert np.array_equal(again, valid_schedule)


def test_repair_never_creates_forbidden_assignments_even_if_infeasible(problem):
    """Saat batas jam 40 (data tidak cukup), repair tetap tidak boleh melanggar aturan lain."""
    cfg = problem.config.copy()
    cfg.max_weekly_hours = 40
    p = build_problem(problem.employees, cfg)
    rng = np.random.default_rng(3)
    fixed = repair_schedule(rng.integers(0, 4, size=(p.n_emp, p.n_days)), p, rng)
    c = count_hard_violations(fixed, p)
    assert c["unavailable"] == c["overtime"] == c["rest"] == c["night_to_morning"] == c["surplus"] == 0
    assert c["shortage"] > 0                   # kekurangan memang tak terhindarkan


def test_csv_files_are_loadable():
    assert len(load_employees()) == 15
    assert len(load_shift_requirements()) == 3
    assert isinstance(ScheduleConfig(shifts=load_shift_requirements()), ScheduleConfig)
