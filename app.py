"""
Smart Shift Scheduler - antarmuka Streamlit.

Jalankan dengan:   streamlit run app.py

File ini HANYA berisi tampilan dan alur interaksi. Seluruh logika algoritma ada di
paket `algorithms/` dan `simulation/`, sedangkan tabel/grafik ada di `visualization/`.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
from datetime import datetime

import pandas as pd
import streamlit as st

from algorithms.fitness import schedule_metrics
from algorithms.genetic_algorithm import GAParams, run_genetic_algorithm
from algorithms.greedy_algorithm import run_greedy_algorithm
from simulation.scheduler import (AVOID_NONE, DATA_DIR, DAY_NAMES, EMPLOYEE_COLUMNS, PREF_FREE,
                                  SKILL_LEVELS, build_problem, days_to_text, default_config,
                                  format_time, load_employees, normalize_employees, parse_days,
                                  validate_employees)
from simulation.validation import check_capacity, validate_schedule
from visualization import charts
from visualization import schedule_view as sv

st.set_page_config(page_title="Smart Shift Scheduler", page_icon=":material/calendar_month:", layout="wide")

PAGES = ["Dashboard", "Data Karyawan", "Pengaturan Shift", "Hasil Optimasi", "Analisis Perbandingan"]
SKILL_OPTIONS = list(SKILL_LEVELS)          # Junior, Menengah, Senior
EMPLOYEE_LABELS = {"id": "ID", "name": "Nama", "skill": "Keterampilan", "preferred_shift": "Shift favorit",
                   "avoid_shift": "Shift dihindari", "unavailable_days": "Hari tidak tersedia"}


# ==========================================================================
# State & utilitas umum
# ==========================================================================
def init_state() -> None:
    """Menyiapkan data awal (sekali per sesi): dataset contoh, konfigurasi, dan parameter GA."""
    ss = st.session_state
    if "initialized" in ss:
        return
    ss.employees = load_employees()
    ss.config = default_config()
    ss.results = None
    ss.page = PAGES[0]
    # Parameter awal GA sesuai spesifikasi proyek. Disimpan di dict biasa (bukan sebagai key widget) karena
    # Streamlit membuang state widget yang tidak ditampilkan; dengan begini nilai bertahan saat pindah halaman.
    ss.ga = {"pop": 50, "gen": 100, "cx": 0.8, "mut": 0.1, "elite": 2, "tour": 3, "seed": 42, "runs": 1}
    # Penghitung untuk mengosongkan form setelah berhasil disimpan
    ss.add_counter = ss.del_counter = ss.upload_counter = 0
    ss.initialized = True


def go(page: str) -> None:
    """Callback tombol: pindah halaman."""
    st.session_state.page = page


def flash(message: str, kind: str = "success") -> None:
    """Menyimpan pesan yang ditampilkan pada render berikutnya (bertahan melewati st.rerun)."""
    st.session_state.flash = (kind, message)


def show_flash() -> None:
    item = st.session_state.pop("flash", None)
    if item:
        getattr(st, item[0])(item[1])


def data_fingerprint() -> str:
    """Sidik jari data + pengaturan; dipakai untuk mendeteksi hasil optimasi yang sudah usang."""
    ss = st.session_state
    raw = ss.employees.to_csv(index=False) + repr(ss.config)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def shift_names() -> list[str]:
    return [s.name for s in st.session_state.config.shifts]


def current_problem():
    """Problem dari data & pengaturan saat ini (None bila data karyawan belum layak)."""
    ss = st.session_state
    if validate_employees(ss.employees, ss.config):
        return None
    return build_problem(ss.employees, ss.config)


# ==========================================================================
# Sidebar
# ==========================================================================
def render_sidebar() -> None:
    ss = st.session_state
    if "goto" in ss:                               # perpindahan halaman yang diminta kode (mis. setelah optimasi)
        ss.page = ss.pop("goto")
    st.sidebar.title("Smart Shift Scheduler")
    st.sidebar.caption("Optimasi jadwal shift dengan Algoritma Genetika dibandingkan Greedy Algorithm.")
    st.sidebar.radio("Menu", PAGES, key="page", label_visibility="collapsed")
    st.sidebar.divider()
    st.sidebar.caption(f"Karyawan: **{len(ss.employees)}**  |  Shift/hari: **{ss.config.n_shifts}**")
    res = ss.results
    if res is None:
        st.sidebar.caption("Hasil optimasi: belum ada")
    else:
        stale = res["fingerprint"] != data_fingerprint()
        st.sidebar.caption(f"Hasil optimasi: {res['time']}" + (" (data sudah berubah)" if stale else ""))


# ==========================================================================
# Halaman 1 - Dashboard
# ==========================================================================
def page_dashboard() -> None:
    ss = st.session_state
    cfg, emp = ss.config, ss.employees

    st.title("Smart Shift Scheduler")
    st.caption("Implementasi Algoritma Genetika untuk Optimasi Penjadwalan Shift Karyawan dengan "
               "Membandingkan Greedy Algorithm.")
    show_flash()

    total_need = sum(s.required for s in cfg.shifts) * cfg.n_days
    cols = st.columns(4)
    cols[0].metric("Jumlah karyawan", len(emp))
    cols[1].metric("Jumlah shift per hari", cfg.n_shifts)
    cols[2].metric("Periode jadwal", f"{cfg.n_days} hari", f"{DAY_NAMES[0]} - {DAY_NAMES[cfg.n_days - 1]}",
                   delta_color="off")
    cols[3].metric("Total kebutuhan", f"{total_need} shift", "per minggu", delta_color="off")

    st.subheader("Ringkasan konfigurasi")
    left, right = st.columns([3, 2])
    with left:
        shifts_df = pd.DataFrame([{
            "Shift": s.name, "Jam": f"{format_time(s.start)} - {format_time(s.end)}",
            "Durasi (jam)": s.duration, "Kebutuhan per hari": s.required, "Minimal senior per hari": s.min_senior,
        } for s in cfg.shifts])
        st.dataframe(shifts_df, hide_index=True, width="stretch")
    with right:
        st.markdown(
            f"**Aturan wajib (hard constraint)**\n"
            f"- Satu shift per karyawan per hari\n"
            f"- Kebutuhan tiap shift terpenuhi tepat\n"
            f"- Tidak dijadwalkan saat tidak tersedia\n"
            f"- Maksimal **{cfg.max_weekly_hours:g} jam** per minggu\n"
            f"- Istirahat minimal **{cfg.min_rest_hours:g} jam** antar shift\n"
            f"- Shift malam tidak boleh langsung disusul shift pagi\n\n"
            f"**Preferensi (soft constraint)**: pemerataan beban kerja, pemerataan shift malam, "
            f"preferensi shift, dan komposisi senior.")

    # Pemeriksaan kelayakan data sebelum optimasi
    problem = current_problem()
    can_run = problem is not None
    if not can_run:
        for message in validate_employees(emp, cfg):
            st.error(message)
    else:
        info = check_capacity(problem)
        if info["messages"]:
            for message in info["messages"]:
                st.warning(message)
        else:
            st.success(f"Kapasitas cukup: kebutuhan {info['required_shifts']} shift/minggu "
                       f"({info['required_hours']:g} jam), kapasitas maksimum {info['capacity_shifts']} shift/minggu.")

    st.subheader("Parameter Genetic Algorithm")
    g = ss.ga                       # widget memakai nilai di g sebagai nilai awal, lalu menuliskan perubahannya kembali
    c = st.columns(3)
    g["pop"] = c[0].number_input("Ukuran populasi", 4, 500, int(g["pop"]), step=1, key="gaw_pop",
                                 help="Jumlah jadwal (kromosom) pada setiap generasi.")
    g["gen"] = c[1].number_input("Jumlah generasi", 1, 2000, int(g["gen"]), step=10, key="gaw_gen",
                                 help="Berapa kali populasi dievolusikan.")
    g["tour"] = c[2].number_input("Ukuran turnamen", 2, 20, int(g["tour"]), step=1, key="gaw_tour",
                                  help="Jumlah peserta pada setiap Tournament Selection.")
    c = st.columns(3)
    g["cx"] = c[0].slider("Crossover rate", 0.0, 1.0, float(g["cx"]), step=0.05, key="gaw_cx",
                          help="Peluang dua orang tua disilangkan (Uniform Crossover).")
    g["mut"] = c[1].slider("Mutation rate", 0.0, 1.0, float(g["mut"]), step=0.01, key="gaw_mut",
                           help="Peluang setiap gen (sel jadwal) diacak ulang (Random Reset Mutation).")
    g["elite"] = min(int(g["elite"]), int(g["pop"]) - 1)         # elitism harus lebih kecil dari populasi
    g["elite"] = c[2].number_input("Elitism (individu terbaik dipertahankan)", 0, int(g["pop"]) - 1, int(g["elite"]),
                                   step=1, key=f"gaw_elite_{int(g['pop'])}")
    c = st.columns(3)
    g["seed"] = c[0].number_input("Seed acak", 0, 999_999, int(g["seed"]), step=1, key="gaw_seed",
                                  help="Seed yang sama menghasilkan hasil GA yang sama (dapat diulang).")
    g["runs"] = c[1].number_input("Jumlah run GA", 1, 30, int(g["runs"]), step=1, key="gaw_runs",
                                  help="Jika lebih dari 1, GA dijalankan berulang dengan seed berbeda untuk menilai "
                                       "konsistensi. Jadwal yang ditampilkan adalah run pertama.")
    if g["mut"] > 0.3:
        st.caption("Mutation rate di atas 0,3 membuat pencarian hampir acak dan biasanya memperlambat konvergensi.")

    if st.button("Mulai Optimasi", type="primary", disabled=not can_run, key="run_btn"):
        if run_optimization():
            ss.goto = "Hasil Optimasi"
            flash("Optimasi selesai. Berikut hasil Genetic Algorithm dan Greedy Algorithm.")
            st.rerun()

    if ss.results is not None:
        st.info(f"Hasil optimasi terakhir dibuat pukul {ss.results['time']}.")
        st.button("Lihat hasil optimasi", on_click=go, args=("Hasil Optimasi",), key="to_results")


def run_optimization() -> bool:
    """Menjalankan Greedy dan GA pada Problem yang SAMA, lalu menyimpan hasilnya di session state."""
    ss = st.session_state
    errors = validate_employees(ss.employees, ss.config)
    if errors:
        for message in errors:
            st.error(message)
        return False

    problem = build_problem(ss.employees, ss.config)
    g = ss.ga
    params = GAParams(population_size=int(g["pop"]), generations=int(g["gen"]),
                      crossover_rate=float(g["cx"]), mutation_rate=float(g["mut"]),
                      elitism=int(g["elite"]), tournament_size=int(g["tour"]), seed=int(g["seed"]))
    n_runs = int(g["runs"])

    bar = st.progress(0.0, text="Menjalankan Greedy Algorithm...")
    greedy = run_greedy_algorithm(problem)

    ga_runs = []
    for run in range(n_runs):
        run_params = dataclasses.replace(params, seed=params.seed + run)

        def update(generation: int, total: int, best, run=run) -> None:
            label = f"Genetic Algorithm, run {run + 1}/{n_runs}: " if n_runs > 1 else "Genetic Algorithm: "
            bar.progress(min(generation / max(total, 1), 1.0),
                         text=f"{label}generasi {generation}/{total} | penalti terbaik {best.total_penalty:.2f}")

        ga_runs.append(run_genetic_algorithm(problem, run_params, progress_callback=update))
    bar.empty()

    ga = ga_runs[0]                                 # jadwal yang ditampilkan = run pertama (seed sesuai input)
    ss.results = {
        "problem": problem, "params": params,
        "ga": ga, "greedy": greedy,
        "m_ga": schedule_metrics(ga.best_schedule, problem, ga.runtime),
        "m_gr": schedule_metrics(greedy.best_schedule, problem, greedy.runtime),
        "run_penalties": [r.best_fitness.total_penalty for r in ga_runs],
        "run_hard": [r.best_fitness.hard_violations for r in ga_runs],
        "run_times": [r.runtime for r in ga_runs],
        "fingerprint": data_fingerprint(),
        "time": datetime.now().strftime("%H:%M:%S"),
    }
    return True


# ==========================================================================
# Halaman 2 - Data Karyawan
# ==========================================================================
def next_employee_id(df: pd.DataFrame) -> str:
    numbers = [int(i[1:]) for i in df["id"] if i[:1] == "E" and i[1:].isdigit()]
    return f"E{(max(numbers) + 1 if numbers else 1):02d}"


def employee_fields(prefix: str, row: dict | None) -> dict:
    """Kolom isian karyawan (dipakai bersama oleh form Tambah dan Ubah)."""
    names = shift_names()
    row = row or {"name": "", "skill": "Junior", "preferred_shift": PREF_FREE,
                  "avoid_shift": AVOID_NONE, "unavailable_days": ""}
    pref_options, avoid_options = [PREF_FREE] + names, [AVOID_NONE] + names

    def index_of(options: list[str], value: str) -> int:
        return options.index(value) if value in options else 0

    name = st.text_input("Nama karyawan", value=row["name"], key=f"{prefix}_name")
    c1, c2, c3 = st.columns(3)
    skill = c1.selectbox("Keterampilan", SKILL_OPTIONS, index=index_of(SKILL_OPTIONS, row["skill"]), key=f"{prefix}_skill")
    preferred = c2.selectbox("Shift favorit", pref_options, index=index_of(pref_options, row["preferred_shift"]),
                             key=f"{prefix}_pref")
    avoid = c3.selectbox("Shift yang dihindari", avoid_options, index=index_of(avoid_options, row["avoid_shift"]),
                         key=f"{prefix}_avoid")
    days = st.multiselect("Hari tidak tersedia (cuti / izin)", DAY_NAMES,
                          default=[DAY_NAMES[i] for i in parse_days(row["unavailable_days"])], key=f"{prefix}_days")
    return {"name": name.strip(), "skill": skill, "preferred_shift": preferred, "avoid_shift": avoid,
            "unavailable_days": days_to_text([DAY_NAMES.index(d) for d in days])}


def check_employee_input(values: dict, df: pd.DataFrame, own_id: str | None = None) -> str | None:
    """Mengembalikan pesan kesalahan untuk isian karyawan, atau None bila valid."""
    if not values["name"]:
        return "Nama karyawan tidak boleh kosong."
    others = df[df["id"] != own_id] if own_id else df
    if others["name"].str.lower().eq(values["name"].lower()).any():
        return f"Nama '{values['name']}' sudah dipakai karyawan lain."
    if values["preferred_shift"] != PREF_FREE and values["preferred_shift"] == values["avoid_shift"]:
        return "Shift favorit dan shift yang dihindari tidak boleh sama."
    return None


def availability_matrix(df: pd.DataFrame) -> pd.DataFrame:
    rows = {}
    for _, r in df.iterrows():
        off = set(parse_days(r["unavailable_days"]))
        rows[f"{r['id']} - {r['name']}"] = ["Tidak" if d in off else "Ya" for d in range(len(DAY_NAMES))]
    return pd.DataFrame(rows, index=DAY_NAMES).T


def style_availability(value: str) -> str:
    return "background-color: #fde2e2; color: #8a1c1c;" if value == "Tidak" else ""


def display_employees(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["unavailable_days"] = out["unavailable_days"].replace("", "-").str.replace(";", ", ", regex=False)
    return out.rename(columns=EMPLOYEE_LABELS)


def page_employees() -> None:
    ss = st.session_state
    st.title("Data Karyawan")
    show_flash()
    emp = ss.employees
    tab_list, tab_add, tab_edit, tab_del, tab_io = st.tabs(["Daftar", "Tambah", "Ubah", "Hapus", "Impor / Simpan"])

    with tab_list:
        c = st.columns(4)
        c[0].metric("Total karyawan", len(emp))
        for col, skill in zip(c[1:], reversed(SKILL_OPTIONS)):
            col.metric(skill, int((emp["skill"] == skill).sum()))
        if emp.empty:
            st.info("Belum ada karyawan. Tambahkan melalui tab Tambah atau muat dataset contoh pada tab Impor / Simpan.")
        else:
            st.dataframe(display_employees(emp), hide_index=True, width="stretch",
                         height=min(50 + 35 * len(emp), 700))
            with st.expander("Matriks ketersediaan per hari (Ya = tersedia)"):
                st.dataframe(availability_matrix(emp).style.map(style_availability), width="stretch")

    with tab_add:
        st.caption("ID karyawan dibuat otomatis.")
        prefix = f"add{ss.add_counter}"
        with st.form(f"add_form_{ss.add_counter}"):
            values = employee_fields(prefix, None)
            submitted = st.form_submit_button("Tambah karyawan", type="primary")
        if submitted:
            error = check_employee_input(values, emp)
            if error:
                st.error(error)
            else:
                new = {"id": next_employee_id(emp), **values}
                ss.employees = pd.concat([emp, pd.DataFrame([new])], ignore_index=True)[EMPLOYEE_COLUMNS]
                ss.add_counter += 1
                flash(f"Karyawan {new['id']} - {new['name']} ditambahkan.")
                st.rerun()

    with tab_edit:
        if emp.empty:
            st.info("Belum ada karyawan untuk diubah.")
        else:
            labels = {r["id"]: f"{r['id']} - {r['name']}" for _, r in emp.iterrows()}
            chosen = st.selectbox("Pilih karyawan", list(labels), format_func=labels.get, key="edit_choice")
            row = emp[emp["id"] == chosen].iloc[0].to_dict()
            with st.form(f"edit_form_{chosen}"):
                values = employee_fields(f"edit_{chosen}", row)
                submitted = st.form_submit_button("Simpan perubahan", type="primary")
            if submitted:
                error = check_employee_input(values, emp, own_id=chosen)
                if error:
                    st.error(error)
                else:
                    idx = ss.employees.index[ss.employees["id"] == chosen][0]
                    for column, value in values.items():
                        ss.employees.at[idx, column] = value
                    flash(f"Data {chosen} diperbarui.")
                    st.rerun()

    with tab_del:
        if emp.empty:
            st.info("Belum ada karyawan untuk dihapus.")
        else:
            labels = {r["id"]: f"{r['id']} - {r['name']}" for _, r in emp.iterrows()}
            picked = st.multiselect("Pilih karyawan yang akan dihapus", list(labels), format_func=labels.get,
                                    key=f"del_pick_{ss.del_counter}")
            confirmed = st.checkbox("Saya yakin ingin menghapus karyawan terpilih", key=f"del_ok_{ss.del_counter}")
            if st.button("Hapus karyawan terpilih", disabled=not (picked and confirmed), key="del_btn"):
                ss.employees = emp[~emp["id"].isin(picked)].reset_index(drop=True)
                ss.del_counter += 1
                flash(f"{len(picked)} karyawan dihapus.")
                st.rerun()

    with tab_io:
        st.markdown("**Simpan / unduh**")
        c = st.columns(3)
        c[0].download_button("Unduh CSV karyawan", sv.to_csv_bytes(emp, index=False), "employees.csv", "text/csv",
                             key="dl_emp", width="stretch")
        if c[1].button("Simpan ke data/employees.csv", width="stretch", key="save_emp",
                       help="Menimpa berkas data/employees.csv sehingga data ikut termuat saat aplikasi dibuka kembali."):
            try:
                emp.to_csv(DATA_DIR / "employees.csv", index=False, encoding="utf-8")
                flash("Data karyawan disimpan ke data/employees.csv.")
            except OSError as exc:
                flash(f"Gagal menyimpan berkas: {exc}", "error")
            st.rerun()
        if c[2].button("Muat ulang dari data/employees.csv", width="stretch", key="reload_emp"):
            ss.employees = load_employees()
            flash("Data karyawan dimuat ulang dari data/employees.csv.")
            st.rerun()

        st.markdown("**Impor dari CSV**")
        st.caption("Kolom yang dikenali: " + ", ".join(EMPLOYEE_COLUMNS) +
                   ". Hari tidak tersedia dipisahkan titik koma, mis. Senin;Jumat. Kolom 'name' wajib ada.")
        upload = st.file_uploader("Pilih berkas CSV", type="csv", key=f"upload_{ss.upload_counter}")
        if upload is not None:
            try:
                df = pd.read_csv(upload, dtype=str, keep_default_na=False)
            except Exception as exc:                         # berkas rusak / bukan CSV
                st.error(f"Berkas tidak dapat dibaca: {exc}")
            else:
                if "name" not in df.columns:
                    st.error("Kolom 'name' tidak ditemukan.")
                else:
                    if "id" not in df.columns:
                        df["id"] = [f"E{i + 1:02d}" for i in range(len(df))]
                    df = normalize_employees(df)
                    problems = validate_employees(df, ss.config)
                    if problems:
                        for message in problems:
                            st.error(message)
                    else:
                        st.success(f"{len(df)} karyawan siap diimpor.")
                        st.dataframe(display_employees(df), hide_index=True, width="stretch")
                        if st.button("Terapkan data ini (mengganti data saat ini)", type="primary", key="apply_upload"):
                            ss.employees = df
                            ss.upload_counter += 1
                            flash(f"{len(df)} karyawan diimpor.")
                            st.rerun()


# ==========================================================================
# Halaman 3 - Pengaturan Shift
# ==========================================================================
def to_time(hours: float) -> dt.time:
    minutes = int(round((hours % 24) * 60)) % (24 * 60)
    return dt.time(minutes // 60, minutes % 60)


def from_time(value: dt.time) -> float:
    return value.hour + value.minute / 60.0


def reset_shift_settings() -> None:
    """Callback: kembalikan pengaturan shift ke nilai awal dan buang state widget form."""
    ss = st.session_state
    for key in [k for k in ss if k.startswith(("sh_", "rule_", "w_"))]:
        del ss[key]
    ss.config = default_config()
    flash("Pengaturan shift dikembalikan ke nilai awal.")


def page_shifts() -> None:
    ss = st.session_state
    cfg = ss.config
    st.title("Pengaturan Shift")
    show_flash()
    st.caption("Ubah jam shift, kebutuhan tenaga kerja, batas jam kerja, dan aturan istirahat. "
               "Pengaturan dipakai oleh Genetic Algorithm dan Greedy Algorithm secara bersamaan.")

    with st.form("shift_form"):
        new_shifts = []
        for i, shift in enumerate(cfg.shifts):
            st.markdown(f"**Shift {shift.name}**")
            c = st.columns(4)
            start = c[0].time_input("Jam mulai", to_time(shift.start), key=f"sh_start_{i}", step=900)
            end = c[1].time_input("Jam selesai", to_time(shift.end), key=f"sh_end_{i}", step=900)
            required = c[2].number_input("Kebutuhan karyawan per hari", 0, 100, int(shift.required), key=f"sh_req_{i}")
            min_senior = c[3].number_input("Minimal karyawan senior", 0, 100, int(shift.min_senior), key=f"sh_sen_{i}")
            new_shifts.append((shift.name, start, end, int(required), int(min_senior)))

        st.markdown("**Batas jam kerja dan istirahat**")
        c = st.columns(2)
        max_hours = c[0].number_input("Jam kerja maksimal per minggu", 8.0, 168.0, float(cfg.max_weekly_hours),
                                      step=1.0, key="rule_max_hours")
        min_rest = c[1].number_input("Istirahat minimal antar shift (jam)", 0.0, 24.0, float(cfg.min_rest_hours),
                                     step=0.5, key="rule_min_rest")
        st.caption("Aturan 'shift malam tidak boleh langsung disusul shift pagi' selalu aktif.")

        with st.expander("Bobot penalti (lanjutan)"):
            st.caption("Bobot menentukan seberapa besar soft constraint memengaruhi total penalti. "
                       "Hard constraint tetap selalu diprioritaskan.")
            c = st.columns(5)
            w_work = c[0].number_input("Beban kerja", 0.0, 1000.0, float(cfg.weight_workload), step=1.0, key="w_work")
            w_night = c[1].number_input("Shift malam", 0.0, 1000.0, float(cfg.weight_night), step=1.0, key="w_night")
            w_pref = c[2].number_input("Preferensi", 0.0, 1000.0, float(cfg.weight_preference), step=0.5, key="w_pref")
            w_skill = c[3].number_input("Komposisi senior", 0.0, 1000.0, float(cfg.weight_skill), step=0.5, key="w_skill")
            w_hard = c[4].number_input("Pelanggaran hard", 1.0, 100000.0, float(cfg.hard_weight), step=100.0, key="w_hard")
        submitted = st.form_submit_button("Simpan pengaturan", type="primary")

    if submitted:
        errors = []
        updated = cfg.copy()
        for shift, (name, start, end, required, min_senior) in zip(updated.shifts, new_shifts):
            if start == end:
                errors.append(f"Shift {name}: jam mulai dan jam selesai tidak boleh sama.")
            if min_senior > required:
                errors.append(f"Shift {name}: minimal senior ({min_senior}) tidak boleh melebihi kebutuhan ({required}).")
            shift.start, shift.end = from_time(start), from_time(end)
            shift.required, shift.min_senior = required, min_senior
        if sum(s.required for s in updated.shifts) == 0:
            errors.append("Total kebutuhan karyawan harus lebih dari 0.")
        updated.max_weekly_hours, updated.min_rest_hours = float(max_hours), float(min_rest)
        if not errors and updated.max_weekly_hours < min(s.duration for s in updated.shifts):
            errors.append("Batas jam kerja mingguan lebih kecil daripada durasi satu shift.")
        updated.weight_workload, updated.weight_night = float(w_work), float(w_night)
        updated.weight_preference, updated.weight_skill, updated.hard_weight = float(w_pref), float(w_skill), float(w_hard)
        if errors:
            for message in errors:
                st.error(message)
        else:
            ss.config = updated
            flash("Pengaturan shift disimpan.")
            st.rerun()

    st.button("Kembalikan ke pengaturan awal", on_click=reset_shift_settings, key="reset_shift")

    st.subheader("Ringkasan pengaturan saat ini")
    st.dataframe(pd.DataFrame([{
        "Shift": s.name, "Jam": f"{format_time(s.start)} - {format_time(s.end)}", "Durasi (jam)": s.duration,
        "Kebutuhan per hari": s.required, "Minimal senior": s.min_senior} for s in cfg.shifts]),
        hide_index=True, width="stretch")
    problem = current_problem()
    if problem is None:
        st.warning("Data karyawan belum valid, pemeriksaan kapasitas dilewati.")
    else:
        info = check_capacity(problem)
        if info["messages"]:
            for message in info["messages"]:
                st.warning(message)
        else:
            st.success(f"Kapasitas cukup: kebutuhan {info['required_shifts']} shift/minggu "
                       f"({info['required_hours']:g} jam), kapasitas maksimum {info['capacity_shifts']} shift/minggu.")


# ==========================================================================
# Halaman 4 & 5 - hasil
# ==========================================================================
def get_results():
    """Mengambil hasil optimasi; menampilkan petunjuk bila belum ada atau sudah usang."""
    res = st.session_state.results
    if res is None:
        st.info("Belum ada hasil optimasi. Jalankan optimasi dari halaman Dashboard.")
        st.button("Ke Dashboard", on_click=go, args=("Dashboard",), key="to_dashboard")
        return None
    if res["fingerprint"] != data_fingerprint():
        st.warning("Data karyawan atau pengaturan shift telah berubah sejak optimasi terakhir. Tabel di bawah masih "
                   "berasal dari data lama; jalankan ulang optimasi dari Dashboard.")
    return res


def render_algorithm_result(title: str, key: str, result, runtime: float, problem, history=None,
                            greedy_penalty: float | None = None) -> None:
    schedule, fit = result.best_schedule, result.best_fitness
    c = st.columns(4)
    c[0].metric("Nilai fitness", f"{fit.fitness:.5f}", help="fitness = 1 / (1 + total penalti); makin besar makin baik.")
    c[1].metric("Total penalti", f"{fit.total_penalty:.2f}")
    c[2].metric("Pelanggaran hard constraint", fit.hard_violations)
    c[3].metric("Waktu komputasi", f"{runtime:.3f} detik")

    report = validate_schedule(schedule, problem)
    if report.is_valid:
        st.success("Jadwal valid: seluruh hard constraint terpenuhi (0 pelanggaran).")
    else:
        st.error(f"Jadwal melanggar {report.total_violations} hard constraint.")
        with st.expander("Rincian pelanggaran"):
            for message in report.messages[:60]:
                st.write("- " + message)

    st.markdown(sv.shift_legend_html(problem), unsafe_allow_html=True)
    df = sv.schedule_to_dataframe(schedule, problem)
    st.dataframe(sv.style_schedule(df), width="stretch", height=38 + 35 * len(df))

    d1, d2 = st.columns(2)
    d1.download_button(f"Unduh jadwal {title} (CSV)", sv.to_csv_bytes(df), f"jadwal_{key}.csv", "text/csv",
                       key=f"dl_csv_{key}", width="stretch")
    d2.download_button(f"Unduh jadwal {title} (Excel)", sv.to_excel_bytes(
        {f"Jadwal {title}"[:31]: (df, True), "Ringkasan": (sv.employee_summary(schedule, problem), False)}),
        f"jadwal_{key}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"dl_xlsx_{key}", width="stretch")

    with st.expander("Pemenuhan kebutuhan per shift (terisi/kebutuhan)"):
        st.dataframe(sv.coverage_table(schedule, problem), width="stretch")
    with st.expander("Ringkasan per karyawan"):
        st.dataframe(sv.employee_summary(schedule, problem), width="stretch")
    with st.expander("Rincian penalti"):
        weighted = fit.soft_details["weighted"]
        st.dataframe(pd.DataFrame({
            "Komponen": ["Beban kerja tidak merata", "Shift malam tidak merata", "Preferensi tidak terpenuhi",
                         "Kekurangan karyawan senior", "Total penalti soft", "Pelanggaran hard x bobot", "TOTAL PENALTI"],
            "Nilai": [round(weighted["workload"], 2), round(weighted["night"], 2), round(weighted["preference"], 2),
                      round(weighted["skill"], 2), round(fit.soft_penalty, 2),
                      round(fit.hard_violations * problem.config.hard_weight, 2), round(fit.total_penalty, 2)]}),
            hide_index=True, width="stretch")
    with st.expander("Heatmap jadwal"):
        st.pyplot(sv.plot_schedule_heatmap(schedule, problem, f"Jadwal {title}"), width="stretch")
    if history:
        with st.expander("Kurva konvergensi", expanded=True):
            st.pyplot(charts.convergence_chart(history, greedy_penalty), width="stretch")


def page_results() -> None:
    st.title("Hasil Optimasi")
    show_flash()
    res = get_results()
    if res is None:
        return
    problem, ga, greedy = res["problem"], res["ga"], res["greedy"]
    p = res["params"]
    st.caption(f"Genetic Algorithm: populasi {p.population_size}, {p.generations} generasi, crossover {p.crossover_rate:g}, "
               f"mutasi {p.mutation_rate:g}, elitism {p.elitism}, seed {p.seed}. Dataset, aturan, dan fungsi objektif "
               f"kedua algoritma identik.")
    tab_ga, tab_gr = st.tabs(["Genetic Algorithm", "Greedy Algorithm"])
    with tab_ga:
        render_algorithm_result("GA", "ga", ga, ga.runtime, problem, ga.history, greedy.best_fitness.total_penalty)
    with tab_gr:
        render_algorithm_result("Greedy", "greedy", greedy, greedy.runtime, problem)


def build_report_workbook(res: dict, comparison: pd.DataFrame) -> bytes:
    """Satu berkas Excel berisi jadwal kedua algoritma, ringkasan per karyawan, dan tabel perbandingan."""
    problem = res["problem"]
    return sv.to_excel_bytes({
        "Jadwal GA": (sv.schedule_to_dataframe(res["ga"].best_schedule, problem), True),
        "Jadwal Greedy": (sv.schedule_to_dataframe(res["greedy"].best_schedule, problem), True),
        "Ringkasan GA": (sv.employee_summary(res["ga"].best_schedule, problem), False),
        "Ringkasan Greedy": (sv.employee_summary(res["greedy"].best_schedule, problem), False),
        "Perbandingan": (comparison.set_index("Metrik"), False),
    })


def page_comparison() -> None:
    st.title("Analisis Perbandingan")
    show_flash()
    res = get_results()
    if res is None:
        return
    problem, ga, greedy, m_ga, m_gr = res["problem"], res["ga"], res["greedy"], res["m_ga"], res["m_gr"]

    st.caption("Kedua algoritma memakai dataset, aturan, dan fungsi objektif yang sama, sehingga perbandingan adil.")
    table, tally = sv.build_comparison_table(m_ga, m_gr)
    st.dataframe(table, hide_index=True, width="stretch")
    c = st.columns(3)
    c[0].metric("Metrik yang unggul di GA", tally["GA"], help="Dari 7 metrik utama (baris 1-7 pada tabel).")
    c[1].metric("Metrik yang unggul di Greedy", tally["Greedy"])
    c[2].metric("Metrik setara", tally["Setara"])

    st.subheader("Kesimpulan otomatis")
    for sentence in sv.build_conclusions(m_ga, m_gr):
        st.markdown(f"- {sentence}")

    st.subheader("Grafik perbandingan")
    names = sv.employee_labels(problem)
    fit_ga, fit_gr = ga.best_fitness, greedy.best_fitness
    left, right = st.columns(2)
    left.pyplot(charts.percent_metrics_chart(m_ga, m_gr), width="stretch")
    right.pyplot(charts.violations_and_penalty_chart(m_ga, m_gr), width="stretch")
    left, right = st.columns(2)
    left.pyplot(charts.per_employee_chart(names, problem.shift_counts(ga.best_schedule),
                                          problem.shift_counts(greedy.best_schedule),
                                          "Pemerataan beban kerja: jumlah shift per karyawan", "shift"), width="stretch")
    right.pyplot(charts.per_employee_chart(names, problem.night_counts(ga.best_schedule),
                                           problem.night_counts(greedy.best_schedule),
                                           "Pemerataan shift malam per karyawan", "shift malam"), width="stretch")
    left, right = st.columns(2)
    keys = ["workload", "night", "preference", "skill"]
    left.pyplot(charts.penalty_breakdown_chart(
        ["Beban kerja", "Shift malam", "Preferensi", "Komposisi senior"],
        [fit_ga.soft_details["weighted"][k] for k in keys], [fit_gr.soft_details["weighted"][k] for k in keys]),
        width="stretch")
    right.pyplot(charts.runtime_chart(ga.runtime, greedy.runtime), width="stretch")
    left, right = st.columns(2)
    left.pyplot(charts.convergence_chart(ga.history, fit_gr.total_penalty), width="stretch")
    right.markdown("**Rincian penalti berbobot**")
    right.dataframe(sv.penalty_breakdown_table(fit_ga, fit_gr), width="stretch")
    right.caption("Total penalti = pelanggaran hard x bobot + penalti soft. Pelanggaran hard selalu diprioritaskan.")

    if len(res["run_penalties"]) > 1:
        st.subheader("Konsistensi Genetic Algorithm antar-run")
        left, right = st.columns(2)
        left.dataframe(sv.run_stats_table(res["run_penalties"], res["run_hard"], fit_gr.total_penalty),
                       width="stretch")
        right.pyplot(charts.run_distribution_chart(res["run_penalties"], fit_gr.total_penalty), width="stretch")

    st.subheader("Ekspor laporan")
    st.download_button("Unduh laporan lengkap (Excel)", build_report_workbook(res, table), "laporan_perbandingan.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_report",
                       type="primary")
    st.download_button("Unduh tabel perbandingan (CSV)", sv.to_csv_bytes(table, index=False),
                       "perbandingan_algoritma.csv", "text/csv", key="dl_cmp_csv")


# ==========================================================================
# Main
# ==========================================================================
def main() -> None:
    init_state()
    render_sidebar()
    {"Dashboard": page_dashboard, "Data Karyawan": page_employees, "Pengaturan Shift": page_shifts,
     "Hasil Optimasi": page_results, "Analisis Perbandingan": page_comparison}[st.session_state.page]()


main()
