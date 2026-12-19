# Smart Shift Scheduler

**Implementasi Algoritma Genetika untuk Optimasi Penjadwalan Shift Karyawan dengan Membandingkan Greedy Algorithm.**

Aplikasi Python + Streamlit yang menyusun jadwal shift 7 hari secara otomatis dengan **Genetic Algorithm (GA)**
dan membandingkannya dengan **Greedy Algorithm** pada dataset, aturan, dan fungsi objektif yang sama.

## Fitur

| Halaman | Isi |
|---|---|
| **Dashboard** | Jumlah karyawan/shift, periode, ringkasan konfigurasi, pemeriksaan kapasitas, parameter GA, tombol **Mulai Optimasi** |
| **Data Karyawan** | Daftar, tambah, ubah, hapus karyawan; keterampilan, shift favorit/dihindari, hari tidak tersedia; impor/ekspor CSV |
| **Pengaturan Shift** | Jam shift, kebutuhan karyawan per shift, batas jam kerja mingguan, istirahat minimal, bobot penalti |
| **Hasil Optimasi** | Jadwal GA dan Greedy (karyawan = baris, hari = kolom), keterangan warna, fitness, total penalti, validasi, konvergensi, ekspor CSV/Excel |
| **Analisis Perbandingan** | Tabel 10 metrik, kesimpulan otomatis, 7 grafik Matplotlib (8 bila memakai multi-run), statistik multi-run GA, ekspor laporan Excel |

## Struktur proyek

```
smart-shift-scheduler/
├── app.py                      # Antarmuka Streamlit (hanya tampilan & alur)
├── algorithms/
│   ├── genetic_algorithm.py    # Loop evolusi GA
│   ├── greedy_algorithm.py     # Algoritma pembanding
│   ├── fitness.py              # Fungsi objektif (dipakai KEDUA algoritma) + metrik
│   └── operators.py            # Inisialisasi, tournament, uniform crossover, random reset, elitism
├── simulation/
│   ├── scheduler.py            # Model data: konfigurasi shift, karyawan, Problem (array NumPy)
│   └── validation.py           # Hard constraint, laporan validasi, cek kapasitas, repair
├── data/
│   ├── employees.csv           # 15 karyawan contoh
│   └── shift_requirements.csv  # 3 shift + kebutuhan
├── visualization/
│   ├── charts.py               # Grafik perbandingan (Matplotlib)
│   └── schedule_view.py        # Tabel jadwal, tabel perbandingan, ekspor CSV/Excel
├── tests/                      # 55 tes pytest
├── docs/PENJELASAN_ALGORITMA.md  # Penjelasan untuk laporan & presentasi
└── requirements.txt
```

Logika algoritma (`algorithms/`, `simulation/`) tidak mengimpor Streamlit, sehingga dapat diuji dan dipakai terpisah.

## Instalasi dan menjalankan

Membutuhkan Python 3.10 atau lebih baru (proyek ini diuji pada Python 3.13).

```bash
cd smart-shift-scheduler
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Aplikasi terbuka di `http://localhost:8501` dengan dataset contoh yang langsung siap dipakai.

Menjalankan tes:

```bash
python -m pytest -q
```

## Cara memakai

1. **Dashboard**: periksa ringkasan dan pesan kapasitas. Atur parameter GA bila perlu (nilai awal: populasi 50,
   100 generasi, crossover 0,8, mutasi 0,1, elitism 2). Klik **Mulai Optimasi**; bilah progres menampilkan
   generasi dan penalti terbaik. Setelah selesai, aplikasi membuka halaman Hasil Optimasi.
2. **Hasil Optimasi**: pilih tab *Genetic Algorithm* atau *Greedy Algorithm*. Setiap jadwal divalidasi ulang
   terhadap seluruh hard constraint dan dapat diunduh sebagai CSV atau Excel (sel diwarnai per shift).
3. **Analisis Perbandingan**: lihat tabel metrik, kesimpulan otomatis, dan grafik. Tombol *Unduh laporan lengkap*
   menghasilkan satu berkas Excel berisi kedua jadwal, ringkasan per karyawan, dan tabel perbandingan.
4. **Data Karyawan** dan **Pengaturan Shift**: ubah data atau aturan, lalu jalankan optimasi lagi.
   Bila data berubah setelah optimasi, aplikasi menampilkan peringatan bahwa hasil sudah usang.

Catatan penggunaan:

- **Jumlah run GA**: GA bersifat acak. Isi lebih dari 1 untuk menjalankannya berulang dengan seed berurutan
  (`seed`, `seed+1`, ...) dan menilai konsistensinya. Jadwal yang ditampilkan adalah run pertama.
- **Simpan ke data/employees.csv** menimpa berkas contoh. Simpan salinannya bila ingin mempertahankan dataset awal.
- Perubahan di aplikasi tersimpan selama sesi browser; gunakan unduh/simpan CSV agar tidak hilang saat halaman dimuat ulang.

## Aturan penjadwalan

**Hard constraint** (wajib; setiap pelanggaran dihitung dan dihukum 1000 poin):

| # | Aturan |
|---|---|
| 1 | Satu karyawan paling banyak satu shift per hari (otomatis oleh representasi matriks) |
| 2 | Jumlah karyawan setiap shift sama dengan kebutuhan (kurang maupun lebih dihitung pelanggaran) |
| 3 | Karyawan tidak dijadwalkan pada hari ia tidak tersedia |
| 4 | Jam kerja mingguan tidak melebihi batas (nilai awal 48 jam, dapat diatur) |
| 5 | Jeda antar dua shift berurutan minimal 11 jam (dapat diatur). Dengan jam shift awal: Siang→Pagi, Malam→Siang, dan Malam→Pagi dilarang |
| 6 | Shift Malam tidak boleh langsung disusul shift Pagi (selalu aktif) |

**Soft constraint** (preferensi; ikut dalam penalti, bobot dapat diatur):

| Komponen | Cara dihitung | Bobot awal |
|---|---|---|
| Pemerataan beban kerja | varians jumlah shift antar karyawan | 10 |
| Pemerataan shift malam | varians jumlah shift malam antar karyawan | 10 |
| Preferensi shift | 0 poin bila sesuai favorit, 1 bila bukan favorit, 2 bila shift yang dihindari | 1 |
| Komposisi senior | kekurangan karyawan senior terhadap minimal per shift | 5 |

**Hard constraint selalu menang.** Jadwal dibandingkan secara leksikografis `(jumlah pelanggaran hard, penalti soft)`,
jadi jadwal dengan pelanggaran hard lebih sedikit selalu dianggap lebih baik berapa pun penalti soft-nya.
Preferensi tidak pernah dapat mengalahkan aturan wajib.

## Cara kerja ringkas

**Genetic Algorithm**: kromosom = matriks 15 x 7 berisi kode shift (0 libur, 1 pagi, 2 siang, 3 malam).
Populasi awal dibuat acak lalu diperbaiki (*repair*). Pada tiap generasi: individu terbaik disalin (elitism),
orang tua dipilih dengan Tournament Selection, disilangkan dengan Uniform Crossover, dimutasi dengan
Random Reset Mutation, lalu anak diperbaiki agar kembali sah dan dievaluasi dengan fungsi fitness
`1 / (1 + total penalti)`.

**Greedy Algorithm**: menyusun jadwal hari demi hari, shift demi shift. Untuk setiap posisi dipilih
kandidat sah (tersedia, belum bekerja hari itu, aturan jam kerja dan istirahat terpenuhi) dengan beban kerja
paling rendah, lalu jumlah shift malam paling sedikit (untuk shift malam), lalu preferensi terbaik.
Karyawan senior diutamakan sampai kebutuhan senior terpenuhi. Keputusan tidak pernah dibatalkan.

Penjelasan lengkap, pseudo-code, contoh, dan kerangka presentasi ada di
[`docs/PENJELASAN_ALGORITMA.md`](docs/PENJELASAN_ALGORITMA.md).

## Hasil percobaan pada dataset contoh

GA dijalankan 10 kali (seed 1-10) untuk setiap pengaturan, populasi 50 dan 100 generasi. Greedy deterministik.
Nilai total penalti makin kecil makin baik.

| Metrik | Greedy | GA (mutasi 0,1, nilai awal) | GA (mutasi 0,02) |
|---|---|---|---|
| Total penalti, rata-rata (rentang) | 42,80 | 38,30 (34,47 - 42,80) | 29,93 (29,13 - 32,13) |
| Run GA yang lebih baik dari Greedy | - | 9 dari 10 (1 run sama) | 10 dari 10 |
| Pelanggaran hard constraint | 0 | 0 pada semua run | 0 pada semua run |
| Preferensi terpenuhi, rata-rata | 78,6% | 80,2% | 85,1% |
| Simpangan baku shift malam, rata-rata | 1,02 | 1,14 | 1,06 |
| Simpangan baku beban kerja, rata-rata | 0,49 | 0,50 | 0,49 |

Cara membaca hasil ini:

- Kedua algoritma menghasilkan jadwal tanpa pelanggaran hard constraint pada dataset contoh. Perbedaan ada di kualitas soft constraint.
- GA unggul pada total penalti dan preferensi, tetapi **Greedy sedikit lebih merata pada pembagian shift malam**
  (1,02 dibanding 1,06 sampai 1,14). GA memperoleh penalti lebih rendah dengan mengorbankan sedikit kemerataan malam demi preferensi.
  Pertukaran ini ditentukan oleh bobot penalti; mengubah bobot dapat mengubah hasilnya.
- Greedy jauh lebih cepat (sekitar 0,002 detik dibanding beberapa detik sampai belasan detik per run GA, tergantung mesin).
- Mutation rate 0,1 (nilai awal sesuai spesifikasi) bukan yang terbaik untuk masalah ini: 0,02 memberi hasil lebih baik dan lebih konsisten.
  Parameter dapat diubah di Dashboard.
- Angka di atas berlaku untuk dataset contoh dan bobot awal; jangan digeneralisasi ke data lain tanpa menjalankan ulang percobaan.

Percobaan dapat diulang dari aplikasi: atur seed = 1 dan Jumlah run GA = 10 di Dashboard.

## Pengujian

`python -m pytest -q` menjalankan 55 tes yang mencakup:

- `test_validation.py`: deteksi setiap hard constraint, aturan istirahat yang dapat diatur, repair, pemeriksaan kapasitas.
- `test_greedy.py`: jadwal valid, deterministik, tidak melanggar aturan lain saat data tidak mencukupi.
- `test_genetic.py`: tiap operator genetika, elitism (penalti tidak pernah memburuk), hard constraint selalu mengalahkan soft,
  hasil dapat diulang dengan seed yang sama, GA dengan parameter awal menghasilkan jadwal valid.
- `test_app.py`: seluruh halaman aplikasi (tanpa browser), alur optimasi, tambah/ubah/hapus karyawan, validasi input,
  pengaturan shift, hasil usang, ekspor CSV/Excel, dan semua grafik.

## Keterbatasan

- Aturan istirahat dan jam kerja diperiksa di dalam satu periode 7 hari; jadwal minggu sebelumnya (mis. Minggu → Senin) tidak diketahui.
- Repair tidak dapat menciptakan kapasitas yang tidak ada. Bila data tidak cukup (mis. batas jam terlalu kecil), kekurangan tenaga kerja
  tetap muncul sebagai pelanggaran dan aplikasi menampilkan peringatan kapasitas di Dashboard.
- Nama shift (Pagi, Siang, Malam) dan jumlahnya tetap tiga; yang dapat diubah adalah jam dan kebutuhannya.
- Data hasil edit disimpan di sesi browser, bukan basis data.

## Pemecahan masalah

| Gejala | Penyebab / solusi |
|---|---|
| `ModuleNotFoundError: streamlit` | Jalankan `pip install -r requirements.txt` di virtual environment yang aktif |
| `ModuleNotFoundError: algorithms` saat pytest | Jalankan pytest dari folder `smart-shift-scheduler` (ada `conftest.py` di sana) |
| Optimasi terasa lama | Kurangi populasi/generasi atau jumlah run GA di Dashboard |
| Muncul pesan kapasitas kurang | Naikkan batas jam mingguan, tambah karyawan, atau kurangi kebutuhan shift |
| Hasil optimasi bertanda "data sudah berubah" | Jalankan ulang optimasi dari Dashboard |
