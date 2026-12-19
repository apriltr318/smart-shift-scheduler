"""
Grafik perbandingan Genetic Algorithm vs Greedy dengan Matplotlib.

Semua fungsi mengembalikan objek `matplotlib.figure.Figure` (tanpa pyplot) sehingga aman
dipakai berulang di Streamlit (`st.pyplot(fig)`) maupun disimpan ke file (`fig.savefig(...)`).

Warna: biru = Genetic Algorithm, oranye = Greedy (dua slot pertama palet kategorikal).
Oranye kurang kontras di latar putih, karena itu nilai selalu dicetak di atas batang
dan datanya juga tersedia dalam bentuk tabel di aplikasi.
"""
from __future__ import annotations

import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

COLOR_GA = "#257de0"
COLOR_GREEDY = "#f47230"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"


def _new_figure(width: float = 6.4, height: float = 3.6):
    fig = Figure(figsize=(width, height), facecolor=SURFACE)
    ax = fig.subplots()
    ax.set_facecolor(SURFACE)
    return fig, ax


def _style_axes(ax, ylabel: str = "", title: str = ""):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8.5)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    if title:
        ax.set_title(title, color=INK, fontsize=11, loc="left", pad=28)


def _legend(ax, ncols: int = 2, **kwargs):
    """Legenda di baris sendiri, rata kiri, tepat di atas area plot (tidak menimpa data)."""
    leg = ax.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0),
                    borderaxespad=0.2, ncols=ncols, **kwargs)
    for text in leg.get_texts():
        text.set_color(MUTED)


def grouped_bar(categories: list[str], ga_values, greedy_values, title: str, ylabel: str = "",
                fmt: str = "{:.1f}", log: bool = False, label_values: bool = True,
                rotate: int = 0, integer_axis: bool = False, ylim: tuple | None = None) -> Figure:
    """Batang berpasangan: Genetic Algorithm vs Greedy untuk beberapa kategori."""
    fig, ax = _new_figure(height=3.8 if rotate else 3.4)
    x = np.arange(len(categories))
    width = 0.36
    bars_ga = ax.bar(x - width / 2 - 0.01, ga_values, width, color=COLOR_GA, label="Genetic Algorithm")
    bars_gr = ax.bar(x + width / 2 + 0.01, greedy_values, width, color=COLOR_GREEDY, label="Greedy")
    if log:
        ax.set_yscale("log")
    if label_values:
        for bars in (bars_ga, bars_gr):
            for bar in bars:
                value = bar.get_height()
                ax.annotate(fmt.format(value), (bar.get_x() + bar.get_width() / 2, value),
                            xytext=(0, 3), textcoords="offset points", ha="center", va="bottom",
                            fontsize=8.5, color=INK)
    ax.set_xticks(x, categories, rotation=rotate, ha="right" if rotate else "center")
    if integer_axis:
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    if ylim:
        ax.set_ylim(*ylim)
    elif log:
        positives = [v for v in list(ga_values) + list(greedy_values) if v > 0]
        if positives:                      # beri ruang di atas batang tertinggi dan di bawah yang terendah
            ax.set_ylim(min(positives) / 4, max(positives) * 6)
    elif not log:
        top = max(max(ga_values, default=0), max(greedy_values, default=0))
        ax.set_ylim(0, top * 1.18 if top > 0 else 1)
    _style_axes(ax, ylabel, title)
    ax.xaxis.grid(False)
    _legend(ax)
    fig.tight_layout()
    return fig


def percent_metrics_chart(m_ga: dict, m_greedy: dict) -> Figure:
    """Pemenuhan kebutuhan, preferensi, dan kebutuhan senior (dalam persen)."""
    keys = [("coverage_pct", "Kebutuhan tenaga\nkerja terpenuhi"), ("preference_pct", "Preferensi\nterpenuhi"),
            ("skill_pct", "Kebutuhan senior\nterpenuhi")]
    return grouped_bar([label for _, label in keys], [m_ga[k] for k, _ in keys], [m_greedy[k] for k, _ in keys],
                       "Persentase pemenuhan", "%", fmt="{:.1f}%", ylim=(0, 118))


def violations_and_penalty_chart(m_ga: dict, m_greedy: dict) -> Figure:
    """Pelanggaran hard constraint dan penalti soft."""
    return grouped_bar(["Pelanggaran\nhard constraint", "Penalti soft\nconstraint"],
                       [m_ga["hard_violations"], m_ga["soft_penalty"]],
                       [m_greedy["hard_violations"], m_greedy["soft_penalty"]],
                       "Pelanggaran aturan dan penalti (makin rendah makin baik)", "", fmt="{:.1f}")


def runtime_chart(runtime_ga: float, runtime_greedy: float) -> Figure:
    """Waktu komputasi (skala logaritmik karena selisihnya bisa ribuan kali lipat)."""
    return grouped_bar(["Waktu komputasi"], [runtime_ga], [runtime_greedy],
                       "Waktu komputasi (skala logaritmik)", "detik", fmt="{:.4f} s", log=True)


def per_employee_chart(names: list[str], ga_values, greedy_values, title: str, ylabel: str) -> Figure:
    """Nilai per karyawan (mis. jumlah shift atau jumlah shift malam)."""
    short = [n.split(" - ")[-1].split()[0] for n in names]       # nama depan agar muat
    return grouped_bar(short, ga_values, greedy_values, title, ylabel, label_values=False,
                       rotate=45, integer_axis=True)


def penalty_breakdown_chart(components: list[str], ga_values, greedy_values) -> Figure:
    """Penalti berbobot per komponen soft constraint."""
    return grouped_bar(components, ga_values, greedy_values, "Sumber penalti soft constraint (berbobot)",
                       "penalti", fmt="{:.1f}")


def convergence_chart(history: list[dict], greedy_penalty: float | None = None) -> Figure:
    """Kurva konvergensi GA: penalti terbaik per generasi, dengan garis acuan hasil Greedy."""
    fig, ax = _new_figure()
    gens = [h["generation"] for h in history]
    best = [h["best_penalty"] for h in history]
    ax.plot(gens, best, color=COLOR_GA, linewidth=2, label="Genetic Algorithm (terbaik per generasi)")
    if greedy_penalty is not None:
        ax.axhline(greedy_penalty, color=COLOR_GREEDY, linewidth=2, linestyle="--", label="Greedy")
    if max(best) > 20 * max(min(best), 1e-9):
        ax.set_yscale("log")
    ax.set_xlabel("Generasi", color=MUTED, fontsize=9)
    _style_axes(ax, "Total penalti (makin rendah makin baik)", "Konvergensi Genetic Algorithm")
    ax.xaxis.grid(False)
    ax.margins(x=0.01)
    _legend(ax)
    fig.tight_layout()
    return fig


def run_distribution_chart(run_penalties: list[float], greedy_penalty: float) -> Figure:
    """Sebaran total penalti dari beberapa kali run GA (seed berbeda) dibanding Greedy."""
    fig, ax = _new_figure()
    xs = np.arange(1, len(run_penalties) + 1)
    ax.scatter(xs, run_penalties, s=55, color=COLOR_GA, edgecolor=SURFACE, linewidth=1.5, zorder=3,
               label="Genetic Algorithm (tiap run)")
    ax.axhline(greedy_penalty, color=COLOR_GREEDY, linewidth=2, linestyle="--", label="Greedy")
    ax.axhline(float(np.mean(run_penalties)), color=COLOR_GA, linewidth=1.2, linestyle=":", label="Rata-rata GA")
    ax.set_xticks(xs)
    ax.set_xlabel("Run ke-", color=MUTED, fontsize=9)
    low = min(min(run_penalties), greedy_penalty)
    high = max(max(run_penalties), greedy_penalty)
    pad = max((high - low) * 0.25, 1.0)
    ax.set_ylim(max(0, low - pad), high + pad)
    _style_axes(ax, "Total penalti", "Konsistensi hasil Genetic Algorithm antar-run")
    ax.xaxis.grid(False)
    _legend(ax, ncols=3)
    fig.tight_layout()
    return fig
