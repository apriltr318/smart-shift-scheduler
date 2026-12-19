"""Pengujian antarmuka Streamlit (tanpa browser, memakai streamlit.testing) dan modul tampilan."""
import io
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from algorithms.fitness import schedule_metrics
from algorithms.genetic_algorithm import GAParams, run_genetic_algorithm
from algorithms.greedy_algorithm import run_greedy_algorithm
from simulation.scheduler import default_problem
from visualization import charts
from visualization import schedule_view as sv

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def new_app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=120).run()


def click(at: AppTest, label: str) -> AppTest:
    return next(b for b in at.button if b.label == label).click().run()


def goto(at: AppTest, page: str) -> AppTest:
    at.session_state.page = page
    return at.run()


# ------------------------------------------------------------ antarmuka
def test_every_page_renders_without_error():
    at = new_app()
    for page in ["Dashboard", "Data Karyawan", "Pengaturan Shift", "Hasil Optimasi", "Analisis Perbandingan"]:
        goto(at, page)
        assert not at.exception, f"{page}: {[e.value for e in at.exception]}"


def test_dashboard_shows_default_configuration():
    at = new_app()
    values = {m.label: m.value for m in at.metric}
    assert values["Jumlah karyawan"] == "15"
    assert values["Jumlah shift per hari"] == "3"
    assert values["Periode jadwal"] == "7 hari"


def test_run_optimization_produces_valid_schedules_for_both_algorithms():
    at = new_app()
    at.number_input(key="gaw_pop").set_value(10)
    at.number_input(key="gaw_gen").set_value(5).run()
    click(at, "Mulai Optimasi")
    assert not at.exception
    assert at.session_state.page == "Hasil Optimasi"
    res = at.session_state.results
    assert res["m_ga"]["hard_violations"] == 0 and res["m_gr"]["hard_violations"] == 0
    assert res["m_ga"]["coverage_pct"] == 100.0 and res["m_gr"]["coverage_pct"] == 100.0
    goto(at, "Analisis Perbandingan")
    assert not at.exception


def test_ga_parameters_persist_when_changing_pages():
    """Regresi: state widget dibuang Streamlit saat halaman lain tampil; parameter harus tetap tersimpan."""
    at = new_app()
    at.number_input(key="gaw_pop").set_value(20).run()
    for page in ["Data Karyawan", "Pengaturan Shift", "Dashboard"]:
        goto(at, page)
        assert not at.exception
    assert at.session_state.ga["pop"] == 20
    assert at.number_input(key="gaw_pop").value == 20


def test_employee_add_edit_delete():
    at = goto(new_app(), "Data Karyawan")

    at.text_input(key="add0_name").set_value("Putri Ayu")
    at.selectbox(key="add0_skill").set_value("Senior")
    at.multiselect(key="add0_days").set_value(["Senin", "Selasa"])
    click(at, "Tambah karyawan")
    emp = at.session_state.employees
    assert len(emp) == 16 and emp.iloc[-1]["id"] == "E16"
    assert emp.iloc[-1]["unavailable_days"] == "Senin;Selasa"

    at.selectbox(key="edit_choice").set_value("E16").run()
    at.text_input(key="edit_E16_name").set_value("Putri Ayu Wulandari")
    click(at, "Simpan perubahan")
    assert at.session_state.employees.iloc[-1]["name"] == "Putri Ayu Wulandari"

    at.multiselect(key="del_pick_0").set_value(["E16"]).run()
    at.checkbox(key="del_ok_0").check().run()
    click(at, "Hapus karyawan terpilih")
    assert len(at.session_state.employees) == 15
    assert not at.exception


def test_employee_input_validation():
    at = goto(new_app(), "Data Karyawan")
    click(at, "Tambah karyawan")                               # nama kosong
    assert any("kosong" in e.value for e in at.error)
    at.text_input(key="add0_name").set_value("andi pratama")   # nama sudah ada (tidak peka huruf besar/kecil)
    click(at, "Tambah karyawan")
    assert any("sudah dipakai" in e.value for e in at.error)
    at.text_input(key="add0_name").set_value("Orang Baru")
    at.selectbox(key="add0_pref").set_value("Siang")
    at.selectbox(key="add0_avoid").set_value("Siang")
    click(at, "Tambah karyawan")
    assert any("tidak boleh sama" in e.value for e in at.error)
    assert len(at.session_state.employees) == 15


def test_shift_settings_are_saved_and_validated():
    at = goto(new_app(), "Pengaturan Shift")
    at.number_input(key="sh_req_0").set_value(4)
    at.number_input(key="rule_max_hours").set_value(44.0)
    click(at, "Simpan pengaturan")
    assert at.session_state.config.shifts[0].required == 4
    assert at.session_state.config.max_weekly_hours == 44.0

    at.number_input(key="sh_sen_1").set_value(9)               # minimal senior > kebutuhan
    click(at, "Simpan pengaturan")
    assert any("tidak boleh melebihi" in e.value for e in at.error)
    assert at.session_state.config.shifts[1].min_senior == 1   # tidak berubah


def test_results_are_flagged_stale_after_data_changes():
    at = new_app()
    at.number_input(key="gaw_pop").set_value(8)
    at.number_input(key="gaw_gen").set_value(3).run()
    click(at, "Mulai Optimasi")
    goto(at, "Data Karyawan")
    at.selectbox(key="edit_choice").set_value("E01").run()
    at.text_input(key="edit_E01_name").set_value("Andi P.")
    click(at, "Simpan perubahan")
    goto(at, "Hasil Optimasi")
    assert any("telah berubah" in w.value for w in at.warning)


def test_results_pages_without_results_show_hint():
    at = goto(new_app(), "Hasil Optimasi")
    assert any("Belum ada hasil" in i.value for i in at.info)


# ------------------------------------------------- tampilan, ekspor, grafik
@pytest.fixture(scope="module")
def solved():
    problem = default_problem()
    ga = run_genetic_algorithm(problem, GAParams(population_size=12, generations=6, seed=3))
    greedy = run_greedy_algorithm(problem)
    return (problem, ga, greedy, schedule_metrics(ga.best_schedule, problem, ga.runtime),
            schedule_metrics(greedy.best_schedule, problem, greedy.runtime))


def test_schedule_table_has_employees_as_rows_and_days_as_columns(solved):
    problem, ga, *_ = solved
    df = sv.schedule_to_dataframe(ga.best_schedule, problem)
    assert df.shape == (15, 7)
    assert list(df.columns)[:2] == ["Senin", "Selasa"]
    assert set(df.to_numpy().ravel()) <= {"Pagi", "Siang", "Malam", "Libur"}


def test_comparison_table_covers_required_metrics(solved):
    *_, m_ga, m_gr = solved
    table, tally = sv.build_comparison_table(m_ga, m_gr)
    text = " ".join(table["Metrik"])
    for expected in ["kebutuhan tenaga kerja", "hard constraint", "beban kerja", "shift malam",
                     "Preferensi", "Waktu komputasi", "Total penalti"]:
        assert expected in text
    assert sum(tally.values()) == 7


def test_conclusions_stay_truthful_when_greedy_is_better():
    m_ga = {"hard_violations": 0, "total_penalty": 50.0, "preference_pct": 70.0, "night_std": 2.0,
            "workload_std": 1.0, "runtime": 8.0}
    m_gr = {"hard_violations": 0, "total_penalty": 40.0, "preference_pct": 80.0, "night_std": 1.0,
            "workload_std": 0.5, "runtime": 0.001}
    text = " ".join(sv.build_conclusions(m_ga, m_gr))
    assert "Total penalti Greedy 40.00" in text and "lebih rendah 20.0% daripada GA" in text
    assert "Greedy lebih baik" in text and "GA lebih baik" not in text


def test_conclusions_report_hard_violations():
    base = {"total_penalty": 5000.0, "preference_pct": 70.0, "night_std": 1.0, "workload_std": 1.0, "runtime": 1.0}
    text = " ".join(sv.build_conclusions({**base, "hard_violations": 3}, {**base, "hard_violations": 1}))
    assert "GA 3, Greedy 1" in text and "Greedy lebih sedikit" in text


def test_excel_export_has_colored_schedule_sheet(solved):
    problem, ga, *_ = solved
    df = sv.schedule_to_dataframe(ga.best_schedule, problem)
    data = sv.to_excel_bytes({"Jadwal GA": (df, True), "Ringkasan": (sv.employee_summary(ga.best_schedule, problem), False)})
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb.sheetnames == ["Jadwal GA", "Ringkasan"]
    ws = wb["Jadwal GA"]
    assert ws.max_row == 16 and ws.max_column == 8
    assert ws["B2"].value in {"Pagi", "Siang", "Malam", "Libur"}
    expected_color = sv.SHIFT_COLORS[sv.LABEL_TO_CODE[ws["B2"].value]].lstrip("#").lower()
    assert ws["B2"].fill.fgColor.rgb.lower().endswith(expected_color)


def test_csv_export_roundtrip(solved):
    problem, ga, *_ = solved
    df = sv.schedule_to_dataframe(ga.best_schedule, problem)
    back = pd.read_csv(io.BytesIO(sv.to_csv_bytes(df)), index_col=0, encoding="utf-8-sig")
    assert back.equals(df)


def test_all_charts_render(solved):
    problem, ga, greedy, m_ga, m_gr = solved
    names = sv.employee_labels(problem)
    figures = [
        charts.percent_metrics_chart(m_ga, m_gr),
        charts.violations_and_penalty_chart(m_ga, m_gr),
        charts.runtime_chart(ga.runtime, greedy.runtime),
        charts.per_employee_chart(names, problem.shift_counts(ga.best_schedule),
                                  problem.shift_counts(greedy.best_schedule), "t", "y"),
        charts.penalty_breakdown_chart(["a", "b"], [1, 2], [2, 1]),
        charts.convergence_chart(ga.history, greedy.best_fitness.total_penalty),
        charts.run_distribution_chart([30.0, 33.0, 31.0], 42.8),
        sv.plot_schedule_heatmap(ga.best_schedule, problem, "Jadwal"),
    ]
    for fig in figures:
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png")
        assert buffer.tell() > 1000
