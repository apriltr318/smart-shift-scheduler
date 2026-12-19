"""
Validasi dan perbaikan (repair) jadwal.

HARD CONSTRAINT (aturan wajib) yang diperiksa:
  1. satu_shift_per_hari   : nilai sel harus 0..3 (satu sel = satu shift per hari)
  2. kekurangan / kelebihan: jumlah karyawan tiap shift harus sama dengan kebutuhan
  3. tidak_tersedia        : karyawan tidak boleh dijadwalkan di hari ia tidak tersedia
  4. lembur                : jam kerja mingguan tidak boleh melebihi batas
  5. istirahat             : jeda antar dua shift berurutan >= minimal istirahat
  6. malam_ke_pagi         : shift Malam tidak boleh langsung disusul shift Pagi

Catatan: pemerataan beban kerja, pemerataan shift malam, preferensi, dan
keterampilan adalah SOFT constraint -> dihitung di algorithms/fitness.py.
Batas antar-minggu (hari Minggu -> Senin minggu berikutnya) tidak diperiksa
karena jadwal minggu sebelumnya tidak diketahui.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .scheduler import DAY_NAMES, MALAM, PAGI, SHIFT_LABELS, Problem

HARD_RULE_LABELS = {
    "invalid_value": "Nilai shift tidak valid (aturan 1 shift/hari)",
    "shortage": "Kekurangan tenaga kerja pada shift",
    "surplus": "Kelebihan tenaga kerja pada shift",
    "unavailable": "Dijadwalkan saat tidak tersedia",
    "overtime": "Melebihi batas jam kerja mingguan",
    "rest": "Waktu istirahat antar shift kurang",
    "night_to_morning": "Shift Malam langsung disusul shift Pagi",
}


# --------------------------------------------------------------------------
# Penghitungan pelanggaran (cepat, dipakai berulang oleh fitness)
# --------------------------------------------------------------------------
def slot_counts(schedule: np.ndarray, n_shifts: int) -> np.ndarray:
    """Jumlah karyawan per (shift, hari). Bentuk: (n_shifts, n_days)."""
    return np.stack([(schedule == s).sum(axis=0) for s in range(1, n_shifts + 1)])


def count_hard_violations(schedule: np.ndarray, problem: Problem) -> dict[str, int]:
    """Menghitung jumlah pelanggaran tiap hard constraint."""
    cfg = problem.config
    S = np.asarray(schedule)
    invalid = int(np.sum((S < 0) | (S > problem.n_shifts)))
    S = np.clip(S, 0, problem.n_shifts)

    # Aturan 3: karyawan tidak tersedia
    unavailable = int(np.sum((S > 0) & ~problem.available))

    # Aturan 2: kebutuhan tenaga kerja per shift per hari
    diff = slot_counts(S, problem.n_shifts) - problem.required[:, None]
    shortage = int(np.maximum(-diff, 0).sum())
    surplus = int(np.maximum(diff, 0).sum())

    # Aturan 4: batas jam kerja mingguan (dihitung dalam satuan "shift berlebih")
    hours = problem.hours_per_employee(S)
    excess = np.maximum(hours - cfg.max_weekly_hours, 0.0)
    overtime = int(np.ceil(excess / problem.durations[1:].min() - 1e-9).sum())

    # Aturan 5 & 6: jeda antar shift pada hari yang berurutan
    prev, cur = S[:, :-1], S[:, 1:]
    both = (prev > 0) & (cur > 0)
    night_to_morning_mask = both & (prev == MALAM) & (cur == PAGI)
    short_rest_mask = both & (problem.rest_gap[prev, cur] < cfg.min_rest_hours)
    rest = int((short_rest_mask & ~night_to_morning_mask).sum())     # tidak dihitung ganda
    night_to_morning = int(night_to_morning_mask.sum())

    return {
        "invalid_value": invalid,
        "shortage": shortage,
        "surplus": surplus,
        "unavailable": unavailable,
        "overtime": overtime,
        "rest": rest,
        "night_to_morning": night_to_morning,
    }


# --------------------------------------------------------------------------
# Laporan validasi terperinci (untuk ditampilkan ke pengguna)
# --------------------------------------------------------------------------
@dataclass
class ValidationReport:
    counts: dict[str, int]
    messages: list[str] = field(default_factory=list)

    @property
    def total_violations(self) -> int:
        return sum(self.counts.values())

    @property
    def is_valid(self) -> bool:
        return self.total_violations == 0


def validate_schedule(schedule: np.ndarray, problem: Problem) -> ValidationReport:
    """Memeriksa jadwal terhadap seluruh hard constraint dan menjelaskan pelanggarannya."""
    cfg = problem.config
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    names = problem.employees["name"].tolist()
    msgs: list[str] = []

    # Kebutuhan tenaga kerja
    counts = slot_counts(S, problem.n_shifts)
    for s in range(problem.n_shifts):
        for d in range(problem.n_days):
            need, got = int(problem.required[s]), int(counts[s, d])
            if got < need:
                msgs.append(f"{DAY_NAMES[d]} shift {cfg.shifts[s].name}: kurang {need - got} karyawan "
                            f"(butuh {need}, terisi {got}).")
            elif got > need:
                msgs.append(f"{DAY_NAMES[d]} shift {cfg.shifts[s].name}: kelebihan {got - need} karyawan "
                            f"(butuh {need}, terisi {got}).")

    # Ketersediaan
    for e, d in zip(*np.nonzero((S > 0) & ~problem.available)):
        msgs.append(f"{names[e]} dijadwalkan shift {SHIFT_LABELS[int(S[e, d])]} pada {DAY_NAMES[d]} "
                    f"padahal tidak tersedia.")

    # Jam kerja mingguan
    hours = problem.hours_per_employee(S)
    for e in np.flatnonzero(hours > cfg.max_weekly_hours + 1e-9):
        msgs.append(f"{names[e]}: {hours[e]:g} jam/minggu melebihi batas {cfg.max_weekly_hours:g} jam.")

    # Istirahat & malam -> pagi
    for e in range(problem.n_emp):
        for d in range(problem.n_days - 1):
            a, b = int(S[e, d]), int(S[e, d + 1])
            if a == 0 or b == 0:
                continue
            if a == MALAM and b == PAGI:
                msgs.append(f"{names[e]}: shift Malam ({DAY_NAMES[d]}) langsung disusul shift Pagi "
                            f"({DAY_NAMES[d + 1]}).")
            elif problem.rest_gap[a, b] < cfg.min_rest_hours:
                msgs.append(f"{names[e]}: istirahat hanya {problem.rest_gap[a, b]:g} jam antara shift "
                            f"{SHIFT_LABELS[a]} ({DAY_NAMES[d]}) dan {SHIFT_LABELS[b]} ({DAY_NAMES[d + 1]}) "
                            f"(minimal {cfg.min_rest_hours:g} jam).")

    return ValidationReport(counts=count_hard_violations(S, problem), messages=msgs)


# --------------------------------------------------------------------------
# Pemeriksaan kelayakan data (apakah masalahnya mungkin terpenuhi?)
# --------------------------------------------------------------------------
def check_capacity(problem: Problem) -> dict:
    """Pemeriksaan cepat: apakah jumlah karyawan & batas jam cukup untuk memenuhi kebutuhan?

    Ini syarat perlu (bukan syarat cukup). Bila gagal, tidak ada jadwal yang bisa
    memenuhi semua hard constraint, apa pun algoritmanya.
    """
    cfg = problem.config
    req_per_day = int(problem.required.sum())
    required_shifts = req_per_day * problem.n_days
    required_hours = float((problem.required * problem.durations[1:]).sum() * problem.n_days)
    avg_dur = required_hours / required_shifts if required_shifts else 8.0

    max_by_hours = int(np.floor(cfg.max_weekly_hours / avg_dur + 1e-9))
    capacity = int(np.minimum(problem.available.sum(axis=1), max_by_hours).sum())

    messages = []
    if capacity < required_shifts:
        messages.append(
            f"Kapasitas maksimum {capacity} shift/minggu lebih kecil daripada kebutuhan {required_shifts} shift/minggu "
            f"({required_hours:g} jam). Naikkan batas jam mingguan, tambah karyawan, atau kurangi kebutuhan shift.")
    short_days = [DAY_NAMES[d] for d in range(problem.n_days)
                  if problem.available[:, d].sum() < req_per_day]
    if short_days:
        messages.append(f"Karyawan yang tersedia kurang dari {req_per_day} orang pada: {', '.join(short_days)}.")
    senior_needed = int(problem.min_senior.sum())
    if senior_needed > int(problem.is_senior.sum()):
        messages.append("Jumlah karyawan senior lebih sedikit daripada kebutuhan senior per hari "
                        "(hanya memengaruhi soft constraint keterampilan).")

    return {
        "required_shifts": required_shifts,
        "required_hours": required_hours,
        "capacity_shifts": capacity,
        "slack": capacity - required_shifts,
        "feasible_hint": not messages or all("senior" in m for m in messages),
        "messages": messages,
    }


# --------------------------------------------------------------------------
# Repair
# --------------------------------------------------------------------------
def valid_candidates(S: np.ndarray, hours: np.ndarray, d: int, s: int, problem: Problem) -> np.ndarray:
    """Indeks karyawan yang BOLEH ditambahkan ke shift s pada hari d tanpa melanggar hard constraint."""
    cfg = problem.config
    gap, min_rest = problem.rest_gap, cfg.min_rest_hours
    ok = (S[:, d] == 0) & problem.available[:, d] & (hours + problem.durations[s] <= cfg.max_weekly_hours + 1e-9)
    if d > 0:
        prev = S[:, d - 1]
        ok &= (gap[prev, s] >= min_rest) & ~((prev == MALAM) & (s == PAGI))
    if d < problem.n_days - 1:
        nxt = S[:, d + 1]
        ok &= (gap[s, nxt] >= min_rest) & ~((s == MALAM) & (nxt == PAGI))
    return np.flatnonzero(ok)


def _eject_plan(S: np.ndarray, hours: np.ndarray, e: int, d: int, s: int,
                problem: Problem, rng: np.random.Generator) -> list[tuple[int, int]]:
    """Daftar penugasan (hari, shift) milik karyawan e yang HARUS dikeluarkan agar e dapat
    menempati shift s pada hari d tanpa melanggar hard constraint."""
    cfg = problem.config
    dur, gap = problem.durations, problem.rest_gap
    removed: list[tuple[int, int]] = []
    if S[e, d] > 0:                                          # penugasan lama di hari yang sama
        removed.append((d, int(S[e, d])))
    if d > 0 and S[e, d - 1] > 0:
        prev = int(S[e, d - 1])
        if gap[prev, s] < cfg.min_rest_hours or (prev == MALAM and s == PAGI):
            removed.append((d - 1, prev))
    if d < problem.n_days - 1 and S[e, d + 1] > 0:
        nxt = int(S[e, d + 1])
        if gap[s, nxt] < cfg.min_rest_hours or (s == MALAM and nxt == PAGI):
            removed.append((d + 1, nxt))
    total = hours[e] + dur[s] - sum(dur[rs] for _, rs in removed)
    if total > cfg.max_weekly_hours + 1e-9:                  # jam kerja berlebih -> keluarkan shift lain
        taken = {rd for rd, _ in removed} | {d}
        others = [x for x in np.flatnonzero(S[e] > 0) if x not in taken]
        rng.shuffle(others)
        for x in others:
            removed.append((int(x), int(S[e, x])))
            total -= dur[S[e, x]]
            if total <= cfg.max_weekly_hours + 1e-9:
                break
    return removed


def repair_schedule(schedule: np.ndarray, problem: Problem,
                    rng: np.random.Generator | None = None, noise: float = 1.0,
                    max_ejections: int = 300) -> np.ndarray:
    """Memperbaiki jadwal agar sebisa mungkin memenuhi seluruh hard constraint.

    Urutan perbaikan:
      1. Hapus penugasan pada hari karyawan tidak tersedia.
      2. Hapus shift yang melanggar istirahat / malam -> pagi (shift yang lebih akhir dikosongkan).
      3. Kurangi shift bila jam mingguan melebihi batas.
      4. Kurangi karyawan pada shift yang kelebihan (yang beban kerjanya paling tinggi dikeluarkan).
      5. Tambah karyawan pada shift yang kekurangan, memilih kandidat yang sah dengan
         beban kerja paling rendah (ditambah sedikit keacakan agar populasi tetap beragam).
      6. Bila ada shift yang tetap kekurangan karena tidak ada kandidat sah, lakukan "ejection chain":
         pindahkan karyawan lain ke shift itu, lalu isi ulang slot yang ia tinggalkan.

    Repair TIDAK menjamin sukses bila datanya memang tidak cukup (lihat check_capacity);
    pelanggaran yang tersisa akan tetap dihukum oleh fungsi fitness.
    """
    rng = rng if rng is not None else np.random.default_rng()
    cfg = problem.config
    n_days, n_shifts = problem.n_days, problem.n_shifts
    dur, gap, req = problem.durations, problem.rest_gap, problem.required

    S = np.clip(np.asarray(schedule), 0, n_shifts).astype(np.int8)   # astype -> salinan baru

    # 1. Ketersediaan
    S[~problem.available] = 0

    # 2. Istirahat dan malam -> pagi (dari kiri ke kanan)
    for d in range(1, n_days):
        prev, cur = S[:, d - 1], S[:, d]
        bad = (prev > 0) & (cur > 0) & ((gap[prev, cur] < cfg.min_rest_hours) | ((prev == MALAM) & (cur == PAGI)))
        S[bad, d] = 0

    # 3. Batas jam kerja mingguan
    hours = dur[S].sum(axis=1)
    counts = slot_counts(S, n_shifts)
    for e in np.flatnonzero(hours > cfg.max_weekly_hours + 1e-9):
        while hours[e] > cfg.max_weekly_hours + 1e-9:
            worked = np.flatnonzero(S[e] > 0)
            codes = S[e, worked]
            surplus = counts[codes - 1, worked] - req[codes - 1]
            d = int(rng.choice(worked[surplus == surplus.max()]))   # utamakan slot yang kelebihan orang
            s = int(S[e, d])
            counts[s - 1, d] -= 1
            hours[e] -= dur[s]
            S[e, d] = 0

    # 4. Kelebihan tenaga kerja pada suatu shift
    workload = (S > 0).sum(axis=1).astype(float)
    for d in range(n_days):
        for s in range(1, n_shifts + 1):
            members = np.flatnonzero(S[:, d] == s)
            excess = len(members) - int(req[s - 1])
            if excess > 0:
                score = workload[members] + 0.5 * problem.pref_cost[members, s] + rng.uniform(0, noise, len(members))
                drop = members[np.argsort(-score)[:excess]]
                S[drop, d] = 0
                workload[drop] -= 1

    # 5. Kekurangan tenaga kerja -> isi dengan kandidat sah
    hours = dur[S].sum(axis=1)
    counts = slot_counts(S, n_shifts)
    pending = [(d, s) for d in range(n_days) for s in range(1, n_shifts + 1)
               for _ in range(max(int(req[s - 1]) - int(counts[s - 1, d]), 0))]

    def fill(pending_slots):
        """Mengisi slot kosong dengan kandidat sah. Mengembalikan slot yang tidak bisa diisi."""
        pending_slots = list(pending_slots)
        leftover = []
        while pending_slots:
            cands = {slot: valid_candidates(S, hours, slot[0], slot[1], problem) for slot in set(pending_slots)}
            empty = [slot for slot, c in cands.items() if len(c) == 0]
            if empty:                               # slot tanpa kandidat sah
                leftover += [p for p in pending_slots if p in empty]
                pending_slots = [p for p in pending_slots if p not in empty]
                continue
            fewest = min(len(c) for c in cands.values())        # isi slot yang paling sulit lebih dulu
            tight = [slot for slot, c in cands.items() if len(c) == fewest]
            d, s = tight[int(rng.integers(len(tight)))]
            cand = cands[(d, s)]
            score = workload[cand] + 0.5 * problem.pref_cost[cand, s] + rng.uniform(0, noise, len(cand))
            e = int(cand[np.argmin(score)])
            S[e, d] = s
            workload[e] += 1
            hours[e] += dur[s]
            pending_slots.remove((d, s))
        return leftover

    unfilled = fill(pending)

    # 6. Ejection chain: untuk slot yang tidak punya kandidat sah, pindahkan seorang karyawan ke
    #    slot itu, keluarkan penugasannya yang bentrok (istirahat / jam kerja), lalu isi ulang
    #    slot yang ditinggalkan. Diulang beberapa kali (pencarian lokal acak).
    steps = 0
    while unfilled and steps < max_ejections:
        steps += 1
        d, s = unfilled.pop(int(rng.integers(len(unfilled))))
        pool = np.flatnonzero(problem.available[:, d] & (S[:, d] != s))
        if len(pool) == 0:
            unfilled.append((d, s))
            continue
        plans = [_eject_plan(S, hours, int(e), d, s, problem, rng) for e in pool]
        costs = np.array([len(plan) for plan in plans], dtype=float) + rng.uniform(0, 1.0, len(pool))
        pick = int(np.argmin(costs)) if rng.random() < 0.8 else int(rng.integers(len(pool)))
        e, removed = int(pool[pick]), plans[pick]
        for (rd, rs) in removed:                    # keluarkan penugasan yang bentrok
            S[e, rd] = 0
            hours[e] -= dur[rs]
            workload[e] -= 1
        S[e, d] = s                                 # tempatkan karyawan di slot yang kekurangan
        hours[e] += dur[s]
        workload[e] += 1
        unfilled += fill(removed)          # slot yang ditinggalkan harus diisi orang lain

    return S
