"""
Fungsi fitness (fungsi objektif) yang dipakai OLEH KEDUA algoritma (GA dan Greedy).

Menggunakan fungsi yang sama untuk keduanya membuat perbandingan menjadi adil.

PENALTI
-------
total_penalti = hard_violations x hard_weight  +  soft_penalty

  * HARD  : jumlah pelanggaran aturan wajib (lihat simulation/validation.py).
  * SOFT  : soft_penalty =
        weight_workload   x varians beban kerja antar karyawan
      + weight_night      x varians jumlah shift malam antar karyawan
      + weight_preference x poin ketidaksesuaian preferensi
      + weight_skill      x jumlah kekurangan karyawan senior pada shift

fitness = 1 / (1 + total_penalti)      (makin besar makin baik, maksimum 1)

HARD CONSTRAINT SELALU MENANG
-----------------------------
Dua jadwal dibandingkan secara LEKSIKOGRAFIS lewat `sort_key`:
    (jumlah pelanggaran hard, soft_penalty)
Jadwal dengan pelanggaran hard lebih sedikit selalu dianggap lebih baik, berapa pun
selisih soft_penalty-nya. Jadi preferensi tidak pernah bisa "mengalahkan" aturan wajib.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from simulation.scheduler import REFERENCE_SHIFT_HOURS, Problem
from simulation.validation import count_hard_violations, slot_counts


@dataclass
class FitnessResult:
    """Hasil evaluasi satu jadwal."""
    hard_violations: int
    hard_details: dict
    soft_penalty: float
    soft_details: dict
    total_penalty: float
    fitness: float
    sort_key: tuple = field(default=(0, 0.0))   # (pelanggaran hard, penalti soft) - makin kecil makin baik


def soft_components(schedule: np.ndarray, problem: Problem) -> dict:
    """Menghitung komponen soft constraint (sebelum dikalikan bobot)."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)

    # Beban kerja dalam "satuan shift" (jam / 8) agar shift dengan durasi berbeda tetap adil
    workload = problem.hours_per_employee(S) / REFERENCE_SHIFT_HOURS
    night = problem.night_counts(S)

    # Preferensi: poin per penugasan (favorit = 0, bukan favorit = 1, dihindari = 2)
    rows = np.arange(problem.n_emp)[:, None]
    pref_points = float(problem.pref_cost[rows, S].sum())

    # Keterampilan: kekurangan karyawan senior pada tiap (shift, hari)
    seniors = np.stack([((S == s) & problem.is_senior[:, None]).sum(axis=0)
                        for s in range(1, problem.n_shifts + 1)])
    skill_missing = int(np.maximum(problem.min_senior[:, None] - seniors, 0).sum())

    return {
        "workload_var": float(workload.var()),
        "night_var": float(night.var()),
        "workload_std": float(workload.std()),
        "night_std": float(night.std()),
        "pref_points": pref_points,
        "skill_missing": skill_missing,
    }


def evaluate(schedule: np.ndarray, problem: Problem) -> FitnessResult:
    """Menghitung fitness dan seluruh komponen penalti sebuah jadwal."""
    cfg = problem.config
    hard = count_hard_violations(schedule, problem)
    hard_total = sum(hard.values())
    comp = soft_components(schedule, problem)

    parts = {
        "workload": cfg.weight_workload * comp["workload_var"],
        "night": cfg.weight_night * comp["night_var"],
        "preference": cfg.weight_preference * comp["pref_points"],
        "skill": cfg.weight_skill * comp["skill_missing"],
    }
    soft = float(sum(parts.values()))
    total = hard_total * cfg.hard_weight + soft
    return FitnessResult(
        hard_violations=hard_total,
        hard_details=hard,
        soft_penalty=soft,
        soft_details={**comp, "weighted": parts},
        total_penalty=total,
        fitness=1.0 / (1.0 + total),
        sort_key=(hard_total, soft),
    )


def is_better(a: FitnessResult, b: FitnessResult) -> bool:
    """True bila hasil a lebih baik dari b (hard constraint diprioritaskan)."""
    return a.sort_key < b.sort_key


def schedule_metrics(schedule: np.ndarray, problem: Problem, runtime: float | None = None) -> dict:
    """Metrik yang dibandingkan pada halaman Analisis Perbandingan."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    result = evaluate(S, problem)

    required_total = int(problem.required.sum() * problem.n_days)
    counts = slot_counts(S, problem.n_shifts)
    filled = int(np.minimum(counts, problem.required[:, None]).sum())

    shifts = problem.shift_counts(S)
    nights = problem.night_counts(S)
    assigned = int((S > 0).sum())
    rows = np.arange(problem.n_emp)[:, None]
    pref_ok = int(problem.pref_ok[rows, S][S > 0].sum()) if assigned else 0

    seniors = np.stack([((S == s) & problem.is_senior[:, None]).sum(axis=0)
                        for s in range(1, problem.n_shifts + 1)])
    skill_slots = problem.n_shifts * problem.n_days
    skill_met = int((seniors >= problem.min_senior[:, None]).sum())

    return {
        "coverage_pct": 100.0 * filled / required_total if required_total else 100.0,
        "shortage": result.hard_details["shortage"],
        "surplus": result.hard_details["surplus"],
        "hard_violations": result.hard_violations,
        "hard_details": result.hard_details,
        "workload_std": float(shifts.std()),
        "workload_min": int(shifts.min()), "workload_max": int(shifts.max()),
        "night_std": float(nights.std()),
        "night_min": int(nights.min()), "night_max": int(nights.max()),
        "preference_pct": 100.0 * pref_ok / assigned if assigned else 100.0,
        "skill_pct": 100.0 * skill_met / skill_slots,
        "soft_penalty": result.soft_penalty,
        "total_penalty": result.total_penalty,
        "fitness": result.fitness,
        "runtime": runtime,
    }
