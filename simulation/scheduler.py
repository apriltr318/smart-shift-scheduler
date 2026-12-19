"""
Model data penjadwalan Smart Shift Scheduler.

Modul ini berisi:
  - konstanta (nama hari, kode shift),
  - ShiftDef & ScheduleConfig  -> konfigurasi shift, aturan, dan bobot penalti,
  - Problem                    -> data karyawan + konfigurasi yang sudah diubah ke array NumPy,
  - fungsi pemuat CSV.

REPRESENTASI JADWAL (kromosom)
------------------------------
Jadwal adalah matriks NumPy berukuran (jumlah_karyawan x jumlah_hari).
Setiap sel berisi kode shift:

    0 = Libur   1 = Pagi   2 = Siang   3 = Malam

Karena satu sel hanya bisa berisi satu nilai, aturan "satu karyawan hanya
boleh mendapat satu shift per hari" otomatis terpenuhi oleh representasinya.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Konstanta
# --------------------------------------------------------------------------
DAY_NAMES = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

LIBUR, PAGI, SIANG, MALAM = 0, 1, 2, 3
SHIFT_LABELS = {LIBUR: "Libur", PAGI: "Pagi", SIANG: "Siang", MALAM: "Malam"}
SHIFT_ORDER = ["Pagi", "Siang", "Malam"]          # urutan kode 1, 2, 3

SKILL_LEVELS = {"Junior": 1, "Menengah": 2, "Senior": 3}
SENIOR_LEVEL = 3

PREF_FREE = "Bebas"        # karyawan tidak punya shift favorit
AVOID_NONE = "Tidak ada"   # karyawan tidak punya shift yang dihindari

REFERENCE_SHIFT_HOURS = 8.0   # dipakai untuk mengubah jam kerja menjadi "satuan shift"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
EMPLOYEE_COLUMNS = ["id", "name", "skill", "preferred_shift", "avoid_shift", "unavailable_days"]


# --------------------------------------------------------------------------
# Utilitas waktu
# --------------------------------------------------------------------------
def parse_time(text: str) -> float:
    """'07:30' -> 7.5 (jam desimal)."""
    hour, minute = str(text).strip().split(":")[:2]
    return int(hour) + int(minute) / 60.0


def format_time(value: float) -> str:
    """7.5 -> '07:30'."""
    total_minutes = int(round((value % 24) * 60))
    return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"


# --------------------------------------------------------------------------
# Konfigurasi
# --------------------------------------------------------------------------
@dataclass
class ShiftDef:
    """Definisi satu jenis shift."""
    name: str
    start: float            # jam mulai (0-24)
    end: float              # jam selesai (0-24); boleh lebih kecil dari start (shift lintas tengah malam)
    required: int           # kebutuhan karyawan per hari
    min_senior: int = 0     # minimal karyawan senior per hari (soft constraint keterampilan)

    @property
    def duration(self) -> float:
        """Durasi shift dalam jam. Shift malam 23:00-07:00 => 8 jam."""
        d = (self.end - self.start) % 24
        return d if d > 0 else 24.0

    @property
    def label(self) -> str:
        return f"{self.name} ({format_time(self.start)}-{format_time(self.end)})"


@dataclass
class ScheduleConfig:
    """Seluruh pengaturan aturan penjadwalan (dapat diubah dari aplikasi)."""
    shifts: list[ShiftDef]
    n_days: int = 7
    # --- Hard constraint ---
    max_weekly_hours: float = 48.0     # batas jam kerja per karyawan per minggu
    min_rest_hours: float = 11.0       # jeda istirahat minimum antara dua shift berurutan
    # --- Bobot penalti ---
    hard_weight: float = 1000.0        # bobot 1 pelanggaran hard constraint (hanya untuk tampilan total penalti)
    weight_workload: float = 10.0      # ketidakmerataan beban kerja (x varians jumlah shift antar karyawan)
    weight_night: float = 10.0         # ketidakmerataan shift malam (x varians jumlah shift malam antar karyawan)
    weight_preference: float = 1.0     # ketidaksesuaian preferensi (x poin preferensi)
    weight_skill: float = 5.0          # kekurangan karyawan senior per shift

    @property
    def n_shifts(self) -> int:
        return len(self.shifts)

    def copy(self) -> "ScheduleConfig":
        shifts = [ShiftDef(s.name, s.start, s.end, s.required, s.min_senior) for s in self.shifts]
        data = {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "shifts"}
        return ScheduleConfig(shifts=shifts, **data)


def load_shift_requirements(path: str | Path | None = None) -> list[ShiftDef]:
    """Membaca data/shift_requirements.csv menjadi daftar ShiftDef."""
    path = Path(path) if path else DATA_DIR / "shift_requirements.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    shifts = []
    for _, row in df.iterrows():
        shifts.append(ShiftDef(
            name=row["shift"].strip(),
            start=parse_time(row["start"]),
            end=parse_time(row["end"]),
            required=int(row["required"]),
            min_senior=int(row.get("min_senior", 0) or 0),
        ))
    return shifts


def default_config() -> ScheduleConfig:
    """Konfigurasi awal: 3 shift dari shift_requirements.csv, periode 7 hari."""
    return ScheduleConfig(shifts=load_shift_requirements())


# --------------------------------------------------------------------------
# Data karyawan
# --------------------------------------------------------------------------
def load_employees(path: str | Path | None = None) -> pd.DataFrame:
    """Membaca data/employees.csv menjadi DataFrame dengan kolom EMPLOYEE_COLUMNS."""
    path = Path(path) if path else DATA_DIR / "employees.csv"
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    return normalize_employees(df)


def normalize_employees(df: pd.DataFrame) -> pd.DataFrame:
    """Memastikan kolom lengkap dan nilai kosong terisi default."""
    df = df.copy()
    for col in EMPLOYEE_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df = df[EMPLOYEE_COLUMNS].fillna("").astype(str)
    df["preferred_shift"] = df["preferred_shift"].replace("", PREF_FREE)
    df["avoid_shift"] = df["avoid_shift"].replace("", AVOID_NONE)
    df["skill"] = df["skill"].replace("", "Junior")
    return df.reset_index(drop=True)


def parse_days(text: str) -> list[int]:
    """'Senin;Jumat' -> [0, 4]. Mengabaikan nama yang tidak dikenali."""
    if not text:
        return []
    parts = str(text).replace(",", ";").split(";")
    lookup = {name.lower(): i for i, name in enumerate(DAY_NAMES)}
    return [lookup[p.strip().lower()] for p in parts if p.strip().lower() in lookup]


def days_to_text(day_indices: list[int]) -> str:
    return ";".join(DAY_NAMES[i] for i in sorted(set(day_indices)))


def validate_employees(df: pd.DataFrame, config: ScheduleConfig | None = None) -> list[str]:
    """Mengembalikan daftar pesan kesalahan data karyawan (kosong = valid)."""
    errors = []
    if df.empty:
        errors.append("Data karyawan kosong. Tambahkan minimal satu karyawan.")
        return errors
    if df["id"].duplicated().any():
        errors.append("Terdapat ID karyawan yang duplikat.")
    if df["name"].str.strip().eq("").any():
        errors.append("Terdapat karyawan tanpa nama.")
    if df["name"].duplicated().any():
        errors.append("Terdapat nama karyawan yang duplikat.")
    shift_names = [s.name for s in config.shifts] if config else SHIFT_ORDER
    bad_pref = ~df["preferred_shift"].isin(shift_names + [PREF_FREE])
    bad_avoid = ~df["avoid_shift"].isin(shift_names + [AVOID_NONE])
    bad_skill = ~df["skill"].isin(SKILL_LEVELS)
    if bad_pref.any() or bad_avoid.any() or bad_skill.any():
        errors.append("Ada nilai keterampilan/preferensi shift yang tidak dikenali.")
    return errors


# --------------------------------------------------------------------------
# Problem: gabungan data + konfigurasi dalam bentuk array siap hitung
# --------------------------------------------------------------------------
@dataclass
class Problem:
    """Semua data yang dibutuhkan algoritma, sudah dalam bentuk array NumPy.

    Kedua algoritma (Genetic & Greedy) menerima objek Problem yang SAMA,
    sehingga dataset dan aturannya identik dan perbandingannya adil.
    """
    employees: pd.DataFrame
    config: ScheduleConfig
    n_emp: int = field(init=False)
    n_days: int = field(init=False)
    n_shifts: int = field(init=False)
    available: np.ndarray = field(init=False)      # bool (n_emp, n_days)
    pref_cost: np.ndarray = field(init=False)      # float (n_emp, n_shifts+1); biaya menugaskan shift s
    pref_ok: np.ndarray = field(init=False)        # bool  (n_emp, n_shifts+1); True bila sesuai preferensi
    is_senior: np.ndarray = field(init=False)      # bool (n_emp,)
    durations: np.ndarray = field(init=False)      # float (n_shifts+1,); durasi tiap kode shift (libur = 0)
    required: np.ndarray = field(init=False)       # int (n_shifts,)
    min_senior: np.ndarray = field(init=False)     # int (n_shifts,)
    rest_gap: np.ndarray = field(init=False)       # float (n_shifts+1, n_shifts+1)

    def __post_init__(self):
        cfg = self.config
        emp = self.employees.reset_index(drop=True)
        self.employees = emp
        self.n_emp = len(emp)
        self.n_days = cfg.n_days
        self.n_shifts = cfg.n_shifts

        # Ketersediaan per karyawan per hari
        self.available = np.ones((self.n_emp, self.n_days), dtype=bool)
        for e, text in enumerate(emp["unavailable_days"]):
            for d in parse_days(text):
                if d < self.n_days:
                    self.available[e, d] = False

        # Preferensi: avoid = 2 poin, bukan favorit = 1 poin, favorit/bebas = 0
        shift_names = [s.name for s in cfg.shifts]
        self.pref_cost = np.zeros((self.n_emp, self.n_shifts + 1))
        self.pref_ok = np.ones((self.n_emp, self.n_shifts + 1), dtype=bool)
        for e in range(self.n_emp):
            preferred = emp.loc[e, "preferred_shift"]
            avoid = emp.loc[e, "avoid_shift"]
            for s, name in enumerate(shift_names, start=1):
                if avoid == name:
                    self.pref_cost[e, s], self.pref_ok[e, s] = 2.0, False
                elif preferred not in (PREF_FREE, "") and preferred != name:
                    self.pref_cost[e, s], self.pref_ok[e, s] = 1.0, False

        self.is_senior = np.array(
            [SKILL_LEVELS.get(s, 1) >= SENIOR_LEVEL for s in emp["skill"]], dtype=bool)

        self.durations = np.array([0.0] + [s.duration for s in cfg.shifts])
        self.required = np.array([s.required for s in cfg.shifts], dtype=int)
        self.min_senior = np.array([s.min_senior for s in cfg.shifts], dtype=int)

        # Jeda istirahat antara shift hari ke-d (p) dan shift hari ke-(d+1) (q):
        #   gap = (24 + mulai_q) - (mulai_p + durasi_p)
        # Indeks 0 (libur) -> tak terbatas, artinya tidak ada batasan.
        gap = np.full((self.n_shifts + 1, self.n_shifts + 1), np.inf)
        for p, sp in enumerate(cfg.shifts, start=1):
            for q, sq in enumerate(cfg.shifts, start=1):
                gap[p, q] = 24 + sq.start - (sp.start + sp.duration)
        self.rest_gap = gap

    # --- ringkasan beban kerja ---
    def hours_per_employee(self, schedule: np.ndarray) -> np.ndarray:
        return self.durations[schedule].sum(axis=1)

    def shift_counts(self, schedule: np.ndarray) -> np.ndarray:
        return (schedule > 0).sum(axis=1)

    def night_counts(self, schedule: np.ndarray) -> np.ndarray:
        return (schedule == MALAM).sum(axis=1)

    @property
    def night_code(self) -> int:
        return MALAM

    @property
    def morning_code(self) -> int:
        return PAGI


def build_problem(employees: pd.DataFrame, config: ScheduleConfig) -> Problem:
    """Membuat objek Problem dari DataFrame karyawan dan konfigurasi."""
    return Problem(normalize_employees(employees), config)


def default_problem() -> Problem:
    """Problem dari dataset contoh (15 karyawan, 7 hari, 3 shift)."""
    return build_problem(load_employees(), default_config())
