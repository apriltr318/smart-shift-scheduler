"""
Greedy Algorithm sebagai pembanding Genetic Algorithm.

STRATEGI
--------
Jadwal disusun hari demi hari (Senin -> Minggu), dan pada tiap hari shift diisi
berurutan (Pagi -> Siang -> Malam). Untuk setiap shift:

  1. Kumpulkan KANDIDAT yang sah: tersedia, belum punya shift hari itu, tidak melebihi
     batas jam mingguan, dan memenuhi aturan istirahat / malam->pagi terhadap shift kemarin.
  2. Urutkan kandidat berdasarkan prioritas "serakah":
        a) beban kerja paling rendah (jumlah shift yang sudah diterima),
        b) untuk shift Malam: jumlah shift malam paling sedikit,
        c) poin ketidaksesuaian preferensi paling kecil.
  3. Pilih karyawan senior lebih dulu sampai kebutuhan senior shift itu terpenuhi,
     lalu isi sisa kebutuhan dari urutan prioritas.

Greedy hanya mengambil keputusan terbaik SAAT ITU dan tidak pernah membatalkannya,
sehingga bisa terjebak (misalnya kehabisan kandidat pada akhir pekan) -- inilah yang
dibandingkan dengan Genetic Algorithm. Dataset, aturan, dan fungsi objektif yang
dipakai sama persis dengan GA.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from simulation.scheduler import MALAM, PAGI, Problem
from simulation.validation import valid_candidates

from .fitness import FitnessResult, evaluate


@dataclass
class GreedyResult:
    best_schedule: np.ndarray
    best_fitness: FitnessResult
    runtime: float = 0.0


def run_greedy_algorithm(problem: Problem) -> GreedyResult:
    """Menyusun jadwal dengan strategi Greedy. Hasilnya deterministik (selalu sama)."""
    start = time.perf_counter()
    S = np.zeros((problem.n_emp, problem.n_days), dtype=np.int8)
    hours = np.zeros(problem.n_emp)
    workload = np.zeros(problem.n_emp)        # jumlah shift yang sudah diterima
    nights = np.zeros(problem.n_emp)          # jumlah shift malam yang sudah diterima

    for d in range(problem.n_days):
        for s in range(1, problem.n_shifts + 1):
            need = int(problem.required[s - 1])
            min_senior = int(problem.min_senior[s - 1])

            def priority(e: int):
                """Makin kecil makin diprioritaskan (urutan tuple = urutan kriteria)."""
                return (workload[e], nights[e] if s == MALAM else 0, problem.pref_cost[e, s], e)

            chosen: list[int] = []
            for step in range(need):
                # Kandidat sah (aturan yang sama dengan repair milik GA). Karena jadwal disusun maju,
                # hari berikutnya masih kosong sehingga hanya hari sebelumnya yang membatasi.
                cands = [int(e) for e in valid_candidates(S, hours, d, s, problem)]
                if not cands:
                    break                                   # tidak ada kandidat -> shift kekurangan orang
                # Utamakan senior bila kebutuhan senior shift ini belum terpenuhi
                seniors_now = sum(1 for e in chosen if problem.is_senior[e])
                pool = cands
                if seniors_now < min_senior:
                    senior_cands = [e for e in cands if problem.is_senior[e]]
                    if senior_cands:
                        pool = senior_cands
                e = min(pool, key=priority)
                S[e, d] = s
                hours[e] += problem.durations[s]
                workload[e] += 1
                if s == MALAM:
                    nights[e] += 1
                chosen.append(e)

    runtime = time.perf_counter() - start
    return GreedyResult(best_schedule=S, best_fitness=evaluate(S, problem), runtime=runtime)
