"""
Tampilan jadwal (tabel berwarna, heatmap), tabel ringkasan, tabel perbandingan, dan ekspor CSV/Excel.

Modul ini tidak memakai Streamlit sehingga bisa diuji dan dipakai ulang di luar aplikasi.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure

from simulation.scheduler import DAY_NAMES, SHIFT_LABELS, Problem, format_time
from simulation.validation import slot_counts

# Warna shift: tiga slot pertama palet kategorikal (tervalidasi untuk semua pasangan) + abu-abu untuk libur.
# Setiap sel juga memuat teks, sehingga warna bukan satu-satunya penanda.
SHIFT_COLORS = {0: "#e7e7e7", 1: "#f47230", 2: "#00b894", 3: "#257de0"}
SHIFT_TEXT_COLORS = {0: "#666666", 1: "#ffffff", 2: "#ffffff", 3: "#ffffff"}
SHIFT_LETTERS = {0: "L", 1: "P", 2: "S", 3: "M"}
LABEL_TO_CODE = {v: k for k, v in SHIFT_LABELS.items()}


# --------------------------------------------------------------------------
# Tabel jadwal
# --------------------------------------------------------------------------
def employee_labels(problem: Problem) -> list[str]:
    """'E01 - Andi Pratama' untuk setiap karyawan."""
    return [f"{i} - {n}" for i, n in zip(problem.employees["id"], problem.employees["name"])]


def schedule_to_dataframe(schedule: np.ndarray, problem: Problem) -> pd.DataFrame:
    """Jadwal sebagai tabel: karyawan = baris, hari = kolom, isi = Pagi/Siang/Malam/Libur."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    labels = [[SHIFT_LABELS[int(v)] for v in row] for row in S]
    return pd.DataFrame(labels, index=employee_labels(problem), columns=DAY_NAMES[:problem.n_days])


def _cell_style(value: str) -> str:
    code = LABEL_TO_CODE.get(value, 0)
    return (f"background-color: {SHIFT_COLORS[code]}; color: {SHIFT_TEXT_COLORS[code]}; "
            f"text-align: center; font-weight: 600;")


def style_schedule(df: pd.DataFrame):
    """Pewarnaan sel tabel jadwal berdasarkan jenis shift."""
    return df.style.map(_cell_style)


def shift_legend_html(problem: Problem) -> str:
    """Keterangan warna shift (HTML sederhana untuk st.markdown)."""
    items = []
    for code, shift in enumerate(problem.config.shifts, start=1):
        items.append(
            f'<span style="background:{SHIFT_COLORS[code]};color:{SHIFT_TEXT_COLORS[code]};padding:2px 10px;'
            f'border-radius:4px;margin-right:8px;font-weight:600;">{shift.name} '
            f'{format_time(shift.start)}-{format_time(shift.end)}</span>')
    items.append(f'<span style="background:{SHIFT_COLORS[0]};color:{SHIFT_TEXT_COLORS[0]};padding:2px 10px;'
                 f'border-radius:4px;font-weight:600;">Libur</span>')
    return "".join(items)


def employee_summary(schedule: np.ndarray, problem: Problem) -> pd.DataFrame:
    """Ringkasan per karyawan: jumlah shift, jam, shift malam, dan kecocokan preferensi."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    rows = np.arange(problem.n_emp)[:, None]
    ok = problem.pref_ok[rows, S]
    worked = S > 0
    pref_pct = [100.0 * ok[e][worked[e]].mean() if worked[e].any() else 100.0 for e in range(problem.n_emp)]
    data = {
        "Karyawan": employee_labels(problem),
        "Total shift": problem.shift_counts(S),
        "Total jam": problem.hours_per_employee(S),
        "Pagi": (S == 1).sum(axis=1),
        "Siang": (S == 2).sum(axis=1),
        "Malam": (S == 3).sum(axis=1),
        "Libur": (S == 0).sum(axis=1),
        "Sesuai preferensi (%)": np.round(pref_pct, 0),
    }
    return pd.DataFrame(data).set_index("Karyawan")


def coverage_table(schedule: np.ndarray, problem: Problem) -> pd.DataFrame:
    """Terisi/kebutuhan untuk setiap shift pada setiap hari, mis. '5/5'."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    counts = slot_counts(S, problem.n_shifts)
    data = {DAY_NAMES[d]: [f"{counts[s, d]}/{problem.required[s]}" for s in range(problem.n_shifts)]
            for d in range(problem.n_days)}
    return pd.DataFrame(data, index=[s.name for s in problem.config.shifts])


def plot_schedule_heatmap(schedule: np.ndarray, problem: Problem, title: str = "") -> Figure:
    """Heatmap jadwal (baris = karyawan, kolom = hari) dengan huruf L/P/S/M di setiap sel."""
    S = np.clip(np.asarray(schedule), 0, problem.n_shifts)
    cmap = ListedColormap([SHIFT_COLORS[i] for i in range(4)])
    fig = Figure(figsize=(7.5, 0.34 * problem.n_emp + 1.6), facecolor="white")
    ax = fig.subplots()
    ax.imshow(S, cmap=cmap, vmin=0, vmax=3, aspect="auto")
    for e in range(S.shape[0]):
        for d in range(S.shape[1]):
            v = int(S[e, d])
            ax.text(d, e, SHIFT_LETTERS[v], ha="center", va="center", fontsize=9, fontweight="bold",
                    color=SHIFT_TEXT_COLORS[v])
    ax.set_xticks(range(S.shape[1]), DAY_NAMES[:S.shape[1]], fontsize=9, color="#191919")
    ax.set_yticks(range(S.shape[0]), employee_labels(problem), fontsize=8, color="#191919")
    ax.xaxis.tick_top()
    ax.set_xticks(np.arange(-.5, S.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-.5, S.shape[0], 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    if title:
        fig.suptitle(title, fontsize=11, color="#191919", x=0.02, ha="left", y=0.99)
    fig.text(0.02, 0.005, "P = Pagi   S = Siang   M = Malam   L = Libur", fontsize=8, color="#666666")
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    return fig


# --------------------------------------------------------------------------
# Tabel perbandingan GA vs Greedy
# --------------------------------------------------------------------------
# (kunci metrik, label, arah, format, ikut hitungan "siapa unggul")
#   arah: +1 = makin besar makin baik, -1 = makin kecil makin baik.
# Penalti soft & fitness hanya turunan dari total penalti/komponen lain, jadi tidak dihitung ganda.
COMPARISON_ROWS = [
    ("coverage_pct", "Pemenuhan kebutuhan tenaga kerja (%)", +1, "{:.1f}", True),
    ("hard_violations", "Pelanggaran hard constraint", -1, "{:.0f}", True),
    ("workload_std", "Ketidakmerataan beban kerja (simpangan baku shift)", -1, "{:.2f}", True),
    ("night_std", "Ketidakmerataan shift malam (simpangan baku)", -1, "{:.2f}", True),
    ("preference_pct", "Preferensi terpenuhi (%)", +1, "{:.1f}", True),
    ("runtime", "Waktu komputasi (detik)", -1, "{:.4f}", True),
    ("total_penalty", "Total penalti (fungsi objektif sama)", -1, "{:.2f}", True),
    ("skill_pct", "Kebutuhan karyawan senior terpenuhi (%)", +1, "{:.1f}", False),
    ("soft_penalty", "Penalti soft constraint", -1, "{:.2f}", False),
    ("fitness", "Nilai fitness", +1, "{:.5f}", False),
]


def build_comparison_table(m_ga: dict, m_greedy: dict) -> tuple[pd.DataFrame, dict]:
    """Tabel perbandingan beserta hitungan siapa yang lebih baik pada 7 metrik utama.

    Mengembalikan (DataFrame, {"GA": n, "Greedy": n, "Setara": n}).
    """
    rows, tally = [], {"GA": 0, "Greedy": 0, "Setara": 0}
    for key, label, direction, fmt, counted in COMPARISON_ROWS:
        a, b = m_ga.get(key), m_greedy.get(key)
        if a is None or b is None:
            continue
        if abs(a - b) <= 1e-9 + 1e-6 * max(abs(a), abs(b)):
            winner = "Setara"
        else:
            winner = "GA" if (a - b) * direction > 0 else "Greedy"
        if counted:
            tally[winner] += 1
        rows.append({"Metrik": label, "Genetic Algorithm": fmt.format(a), "Greedy": fmt.format(b),
                     "Lebih baik": winner})
    return pd.DataFrame(rows), tally


def penalty_breakdown_table(fit_ga, fit_greedy) -> pd.DataFrame:
    """Rincian penalti berbobot dari kedua algoritma (untuk melihat sumber penalti)."""
    labels = {"workload": "Beban kerja tidak merata", "night": "Shift malam tidak merata",
              "preference": "Preferensi tidak terpenuhi", "skill": "Kekurangan karyawan senior"}
    rows = []
    for key, label in labels.items():
        rows.append({"Komponen": label,
                     "Genetic Algorithm": round(fit_ga.soft_details["weighted"][key], 2),
                     "Greedy": round(fit_greedy.soft_details["weighted"][key], 2)})
    rows.append({"Komponen": "Pelanggaran hard (jumlah)", "Genetic Algorithm": fit_ga.hard_violations,
                 "Greedy": fit_greedy.hard_violations})
    return pd.DataFrame(rows).set_index("Komponen")


def _winner_text(a: float, b: float, lower_is_better: bool) -> str:
    """'GA' / 'Greedy' / 'sama' untuk dua nilai metrik."""
    if abs(a - b) <= 1e-9 + 1e-6 * max(abs(a), abs(b)):
        return "sama"
    return "GA" if (a < b) == lower_is_better else "Greedy"


def build_conclusions(m_ga: dict, m_gr: dict) -> list[str]:
    """Kesimpulan singkat yang dihasilkan otomatis dari angka (bukan teks tetap).

    Semua kalimat dibentuk dari nilai metrik sehingga tetap benar bila hasilnya berubah,
    termasuk ketika Greedy lebih baik pada suatu metrik.
    """
    out: list[str] = []

    # 1. Hard constraint (selalu paling penting)
    h_ga, h_gr = m_ga["hard_violations"], m_gr["hard_violations"]
    if h_ga == 0 and h_gr == 0:
        out.append("Kedua algoritma menghasilkan jadwal yang memenuhi seluruh hard constraint "
                   "(0 pelanggaran, kebutuhan tenaga kerja 100% terpenuhi).")
    else:
        w = _winner_text(h_ga, h_gr, True)
        out.append(f"Pelanggaran hard constraint: GA {h_ga:.0f}, Greedy {h_gr:.0f}"
                   + ("." if w == "sama" else f" ({w} lebih sedikit; hard constraint diprioritaskan di atas soft constraint)."))

    # 2. Total penalti (fungsi objektif yang sama)
    t_ga, t_gr = m_ga["total_penalty"], m_gr["total_penalty"]
    w = _winner_text(t_ga, t_gr, True)
    if w == "sama":
        out.append(f"Total penalti kedua algoritma sama ({t_ga:.2f}).")
    else:
        low, high = (t_ga, t_gr) if w == "GA" else (t_gr, t_ga)
        pct = (high - low) / high * 100 if high else 0.0
        other = "Greedy" if w == "GA" else "GA"
        out.append(f"Total penalti {w} {low:.2f}, lebih rendah {pct:.1f}% daripada {other} ({high:.2f}).")

    # 3. Soft constraint satu per satu
    for key, name, lower, unit in (
        ("preference_pct", "Preferensi terpenuhi", False, "%"),
        ("night_std", "Ketidakmerataan shift malam (simpangan baku)", True, ""),
        ("workload_std", "Ketidakmerataan beban kerja (simpangan baku)", True, ""),
    ):
        a, b = m_ga[key], m_gr[key]
        w = _winner_text(a, b, lower)
        verdict = "setara" if w == "sama" else f"{w} lebih baik"
        out.append(f"{name}: GA {a:.2f}{unit}, Greedy {b:.2f}{unit} ({verdict}).")

    # 4. Waktu komputasi
    r_ga, r_gr = m_ga.get("runtime"), m_gr.get("runtime")
    if r_ga and r_gr:
        faster, slower = ("GA", "Greedy") if r_ga < r_gr else ("Greedy", "GA")
        ratio = max(r_ga, r_gr) / min(r_ga, r_gr)
        out.append(f"{faster} lebih cepat sekitar {ratio:,.0f} kali (GA {r_ga:.3f} detik, Greedy {r_gr:.4f} detik).")

    out.append("GA bersifat stokastik: hasil dapat berubah menurut seed dan parameter. Gunakan beberapa run "
               "(opsi di Dashboard) untuk menilai konsistensinya; Greedy selalu menghasilkan jadwal yang sama.")
    return out


def run_stats_table(run_penalties: list[float], run_hard: list[int], greedy_penalty: float) -> pd.DataFrame:
    """Statistik beberapa kali run GA (seed berbeda) dibandingkan dengan Greedy."""
    pens = np.asarray(run_penalties, dtype=float)
    rows = {
        "Jumlah run GA": len(pens),
        "Total penalti terbaik": round(float(pens.min()), 2),
        "Total penalti rata-rata": round(float(pens.mean()), 2),
        "Total penalti terburuk": round(float(pens.max()), 2),
        "Simpangan baku antar-run": round(float(pens.std()), 2),
        "Total penalti Greedy": round(float(greedy_penalty), 2),
        "Run GA yang lebih baik dari Greedy": f"{int((pens < greedy_penalty - 1e-9).sum())} dari {len(pens)}",
        "Run GA tanpa pelanggaran hard": f"{sum(1 for h in run_hard if h == 0)} dari {len(run_hard)}",
    }
    return pd.DataFrame({"Nilai": rows.values()}, index=list(rows.keys())).astype(str)


# --------------------------------------------------------------------------
# Ekspor
# --------------------------------------------------------------------------
def to_csv_bytes(df: pd.DataFrame, index: bool = True) -> bytes:
    """CSV dengan BOM agar terbuka rapi di Excel."""
    return df.to_csv(index=index).encode("utf-8-sig")


def to_excel_bytes(sheets: dict[str, tuple[pd.DataFrame, bool]]) -> bytes:
    """Menulis beberapa DataFrame ke satu file Excel.

    sheets = {nama_sheet: (DataFrame, apakah_tabel_jadwal)}; sheet jadwal diberi warna shift.
    """
    from openpyxl.styles import Alignment, Font, PatternFill

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, (df, is_schedule) in sheets.items():
            index_name = df.index.name or "Karyawan"
            out = df.rename_axis(index_name).reset_index() if not isinstance(df.index, pd.RangeIndex) else df
            out.to_excel(writer, sheet_name=name[:31], index=False)
            ws = writer.sheets[name[:31]]
            for cell in ws[1]:
                cell.font = Font(bold=True)
            for col_cells in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col_cells)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 10), 60)
            if is_schedule:
                for row in ws.iter_rows(min_row=2, min_col=2):
                    for cell in row:
                        code = LABEL_TO_CODE.get(str(cell.value), 0)
                        cell.fill = PatternFill("solid", fgColor=SHIFT_COLORS[code].lstrip("#"))
                        cell.font = Font(bold=True, color=SHIFT_TEXT_COLORS[code].lstrip("#"))
                        cell.alignment = Alignment(horizontal="center")
    return buffer.getvalue()
