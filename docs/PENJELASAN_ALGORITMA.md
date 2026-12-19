# Penjelasan Algoritma Smart Shift Scheduler

Dokumen ini disusun untuk membantu penulisan laporan akademik dan persiapan presentasi.
Judul: **Implementasi Algoritma Genetika untuk Optimasi Penjadwalan Shift Karyawan dengan Membandingkan Greedy Algorithm.**

Setiap bagian merujuk ke berkas kode yang mengimplementasikannya, sehingga penjelasan dapat dicocokkan dengan program.

---

## 1. Masalah yang diselesaikan

Sebuah unit kerja memiliki 15 karyawan dan harus mengisi tiga shift setiap hari selama 7 hari:

| Shift | Jam | Kebutuhan awal |
|---|---|---|
| Pagi | 07.00 - 15.00 | 5 karyawan |
| Siang | 15.00 - 23.00 | 4 karyawan |
| Malam | 23.00 - 07.00 | 3 karyawan |

Total kebutuhan 12 orang per hari, atau 84 shift per minggu. Dengan 15 karyawan dan batas 48 jam (6 shift) per minggu,
kapasitas maksimum 90 shift per minggu, dan setelah dikurangi hari tidak tersedia menjadi 88. Margin hanya 4 shift,
sehingga masalah ini **ketat**: tidak semua susunan acak dapat memenuhi aturan.

Tujuan: menghasilkan jadwal yang memenuhi semua aturan wajib dan, di antara jadwal yang sah, memiliki beban kerja serta
shift malam yang merata dan sebanyak mungkin memenuhi preferensi karyawan.

---

## 2. Pemodelan

### 2.1 Representasi kromosom (`simulation/scheduler.py`)

Jadwal adalah matriks berukuran **15 baris (karyawan) x 7 kolom (hari)**. Setiap sel (gen) berisi kode shift:

```
0 = Libur   1 = Pagi   2 = Siang   3 = Malam
```

Contoh sebagian kromosom (3 karyawan, 7 hari):

```
          Sen Sel Rab Kam Jum Sab Min
E01        3   0   1   1   1   1   1
E02        1   1   3   0   1   1   0
E03        2   3   0   2   2   2   2
```

Karena satu sel hanya dapat berisi satu nilai, aturan "satu shift per karyawan per hari" terpenuhi otomatis oleh representasinya.
Representasi ini sederhana, mudah dibaca mahasiswa, dan operator genetika dapat bekerja langsung pada matriksnya.

### 2.2 Hard constraint dan soft constraint

| Jenis | Aturan | Perlakuan |
|---|---|---|
| Hard | Kebutuhan tiap shift terpenuhi tepat | Pelanggaran dihitung dan dihukum sangat berat |
| Hard | Tidak dijadwalkan saat tidak tersedia | idem |
| Hard | Jam kerja mingguan tidak melebihi batas | idem |
| Hard | Istirahat minimal antar shift (11 jam) | idem |
| Hard | Shift Malam tidak langsung disusul shift Pagi | idem |
| Soft | Beban kerja merata | Masuk penalti, dapat dikompromikan |
| Soft | Shift malam merata | idem |
| Soft | Preferensi shift | idem |
| Soft | Komposisi senior per shift | idem |

Jeda antar shift dihitung dari jam selesai shift hari ini sampai jam mulai shift hari berikutnya:
`jeda = (24 + mulai_besok) - (mulai_hari_ini + durasi)`. Dengan jam awal, jeda Malam→Pagi = 0 jam, Siang→Pagi = 8 jam,
Malam→Siang = 8 jam, sehingga ketiganya melanggar aturan istirahat 11 jam. Implementasi: `count_hard_violations` di `simulation/validation.py`.

---

## 3. Fungsi objektif dan fitness (`algorithms/fitness.py`)

Kedua algoritma dinilai dengan fungsi yang **persis sama**:

```
total_penalti = (jumlah pelanggaran hard x 1000) + penalti_soft

penalti_soft  = 10 x varians(jumlah shift per karyawan)
              + 10 x varians(jumlah shift malam per karyawan)
              +  1 x poin ketidaksesuaian preferensi
              +  5 x kekurangan karyawan senior

fitness = 1 / (1 + total_penalti)          (0 < fitness <= 1; makin besar makin baik)
```

Poin preferensi per penugasan: 0 bila sesuai shift favorit atau karyawan tidak punya favorit, 1 bila bukan favorit,
2 bila shift yang dihindari. Varians dipakai (bukan simpangan baku) karena menghukum ketimpangan besar lebih berat daripada ketimpangan kecil.

### Mengapa hard constraint tidak dapat dikalahkan oleh preferensi

Menjumlahkan penalti dengan bobot saja tidak cukup menjamin hal ini: bila penalti soft suatu jadwal sangat besar,
jadwal yang melanggar satu aturan dapat tampak lebih baik. Karena itu setiap perbandingan antar jadwal
(seleksi, elitism, pemilihan hasil terbaik) memakai kunci **leksikografis** `(jumlah pelanggaran hard, penalti soft)`:
jadwal dengan pelanggaran hard lebih sedikit selalu menang, berapa pun penalti soft-nya.
Fungsi `is_better` dan atribut `sort_key` mengimplementasikannya; ada tes khusus untuk perilaku ini (`test_hard_constraint_always_beats_soft_penalty`).
Bobot 1000 tetap dipakai agar total penalti yang ditampilkan mencerminkan beratnya pelanggaran.

---

## 4. Genetic Algorithm (`algorithms/genetic_algorithm.py`, `algorithms/operators.py`)

### 4.1 Alur

```mermaid
flowchart TD
    A[Inisialisasi populasi: kromosom acak + repair] --> B[Hitung fitness setiap individu]
    B --> C{Generasi < batas?}
    C -- tidak --> Z[Kembalikan individu terbaik]
    C -- ya --> D[Elitism: salin 2 individu terbaik]
    D --> E[Tournament Selection: pilih 2 orang tua]
    E --> F{Acak < crossover rate?}
    F -- ya --> G[Uniform Crossover]
    F -- tidak --> H[Anak = salinan orang tua]
    G --> I[Random Reset Mutation]
    H --> I
    I --> J[Repair: perbaiki pelanggaran aturan]
    J --> K[Hitung fitness anak]
    K --> L{Populasi baru penuh?}
    L -- tidak --> E
    L -- ya --> C
```

### 4.2 Pseudo-code

```
populasi  <- repair(kromosom_acak) sebanyak ukuran_populasi
ulangi untuk setiap generasi:
    populasi_baru <- salinan n_elit individu terbaik
    selama |populasi_baru| < ukuran_populasi:
        ortu1, ortu2 <- tournament_selection(populasi) dua kali
        jika random() < crossover_rate:  anak1, anak2 <- uniform_crossover(ortu1, ortu2)
        selain itu:                       anak1, anak2 <- salinan ortu1, ortu2
        untuk setiap anak:
            anak <- random_reset_mutation(anak, mutation_rate)
            anak <- repair(anak)
            tambahkan anak ke populasi_baru
    populasi <- populasi_baru
kembalikan individu dengan (pelanggaran hard, penalti soft) terkecil
```

### 4.3 Komponen

| Komponen | Cara kerja | Contoh |
|---|---|---|
| **Inisialisasi** | Tiap sel diisi shift acak dengan peluang sesuai rasio kebutuhan, hari tidak tersedia dikosongkan, lalu diperbaiki | Populasi awal sudah sah, sehingga evolusi fokus pada soft constraint |
| **Tournament Selection** | Ambil 3 individu acak, pilih yang terbaik | Peserta dengan (0, 40), (0, 31), (2, 5) → menang (0, 31). Individu dengan pelanggaran hard tidak menang melawan yang bersih |
| **Uniform Crossover** | Setiap sel dilempar koin; anak 1 mewarisi dari orang tua 1 atau 2 menurut koin, anak 2 sebaliknya | Mask `1 0 1 1 0` → anak 1 = `A1 B2 A3 A4 B5`, anak 2 = `B1 A2 B3 B4 A5` |
| **Random Reset Mutation** | Tiap sel berpeluang `mutation_rate` diganti nilai acak 0-3 | Sel `Pagi` menjadi `Malam` |
| **Elitism** | 2 individu terbaik disalin tanpa diubah | Penalti terbaik tidak pernah memburuk antar generasi (diuji) |
| **Repair** | Lihat 4.4 | Anak hasil crossover/mutasi dikembalikan menjadi jadwal sah |

Parameter awal: populasi 50, 100 generasi, crossover 0,8, mutasi 0,1, elitism 2. Ukuran turnamen 3 adalah tambahan
(dapat diubah). Semuanya dapat diatur dari Dashboard.

### 4.4 Validasi dan repair (`repair_schedule` di `simulation/validation.py`)

Crossover dan mutasi mudah merusak aturan (misalnya menghasilkan 6 orang pada shift yang butuh 5, atau shift Malam diikuti Pagi).
Tanpa repair, hampir seluruh anak melanggar hard constraint dan GA tidak dapat berkembang. Repair bekerja berurutan:

1. Kosongkan penugasan pada hari karyawan tidak tersedia.
2. Kosongkan shift yang melanggar istirahat atau Malam→Pagi (shift yang lebih akhir dikosongkan).
3. Kurangi shift karyawan yang melebihi batas jam mingguan.
4. Keluarkan karyawan berlebih dari shift yang kelebihan orang (yang beban kerjanya paling tinggi dikeluarkan lebih dulu).
5. Isi shift yang kekurangan orang dengan kandidat sah berbeban kerja paling rendah (ditambah sedikit keacakan agar populasi tetap beragam).
   Slot dengan kandidat paling sedikit diisi lebih dulu.
6. Bila ada slot tanpa kandidat sah, lakukan *ejection chain*: pindahkan karyawan lain ke slot itu, keluarkan penugasannya yang bentrok,
   lalu isi ulang slot yang ditinggalkan (maksimal 300 langkah).

Pada dataset contoh, repair mengubah 200 dari 200 kromosom acak menjadi jadwal tanpa pelanggaran (uji pengembangan).
Langkah 6 menentukan keberhasilan ini: tanpanya tidak ada satu pun dari 200 kromosom acak yang menjadi sah (margin kapasitas hanya 4 shift),
dengan batas 60 langkah ejection 140 dari 200 berhasil, dan dengan batas 300 langkah (nilai yang dipakai) 200 dari 200.
Repair **tidak dapat menciptakan kapasitas yang tidak ada**:
bila data memang tidak cukup, sisa pelanggaran tetap dihitung oleh fungsi fitness.

---

## 5. Greedy Algorithm (`algorithms/greedy_algorithm.py`)

### 5.1 Pseudo-code

```
untuk hari = Senin ... Minggu:
    untuk shift = Pagi, Siang, Malam:
        ulangi sebanyak kebutuhan shift:
            kandidat <- karyawan yang tersedia, belum bekerja hari itu,
                        tidak melebihi jam mingguan, memenuhi aturan istirahat dan Malam→Pagi
            jika kandidat kosong: berhenti (shift kekurangan orang)
            jika karyawan senior di shift ini belum cukup dan ada kandidat senior:
                kandidat <- hanya kandidat senior
            pilih kandidat dengan urutan prioritas:
                1. jumlah shift yang sudah diterima paling sedikit
                2. (khusus Malam) jumlah shift malam paling sedikit
                3. poin ketidaksesuaian preferensi paling kecil
            tetapkan karyawan ke shift
```

### 5.2 Ciri dan keterbatasan

- Cepat dan deterministik: input yang sama selalu menghasilkan jadwal yang sama.
- Mengambil keputusan terbaik **saat itu** dan tidak pernah membatalkannya. Pilihan pada Senin tidak mempertimbangkan akibatnya
  pada Jumat, sehingga pada data yang ketat Greedy dapat kehabisan kandidat (kekurangan orang) atau memperoleh preferensi dan
  pemerataan yang kurang optimal.
- Memakai fungsi pengecek kandidat yang sama dengan repair milik GA (`valid_candidates`), sehingga aturan yang ditegakkan identik.

---

## 6. Desain perbandingan yang adil

- **Dataset sama**: keduanya menerima satu objek `Problem` yang dibangun dari data karyawan dan konfigurasi yang sama.
- **Aturan sama**: pengecekan pelanggaran memakai fungsi yang sama (`count_hard_violations`).
- **Fungsi objektif sama**: keduanya dinilai oleh `evaluate` di `fitness.py`.
- **Metrik** (`schedule_metrics`): persentase kebutuhan terpenuhi, pelanggaran hard, simpangan baku beban kerja, simpangan baku shift malam,
  persentase preferensi terpenuhi, persentase kebutuhan senior terpenuhi, total penalti, fitness, dan waktu komputasi.
- **GA bersifat acak**, sehingga satu run tidak cukup. Gunakan fitur *Jumlah run GA* untuk menjalankan GA beberapa kali dengan seed berbeda
  dan laporkan rata-rata, rentang, dan simpangan baku. Greedy cukup satu kali karena deterministik.
- Waktu komputasi GA dan Greedy tidak sebanding secara proses (GA memanggil repair dan evaluasi ribuan kali), jadi laporkan sebagai gambaran biaya,
  bukan sebagai penilaian kualitas.

---

## 7. Hasil percobaan dan pembahasan

Dataset contoh, populasi 50, 100 generasi, 10 run per pengaturan (seed 1-10):

| Metrik | Greedy | GA (mutasi 0,1) | GA (mutasi 0,02) |
|---|---|---|---|
| Total penalti, rata-rata (rentang) | 42,80 | 38,30 (34,47 - 42,80) | 29,93 (29,13 - 32,13) |
| Simpangan baku antar-run | - | 2,32 | 0,86 |
| Run GA lebih baik dari Greedy | - | 9 dari 10 (1 sama) | 10 dari 10 |
| Pelanggaran hard | 0 | 0 di semua run | 0 di semua run |
| Preferensi terpenuhi (rata-rata) | 78,6% | 80,2% | 85,1% |
| Simpangan baku shift malam (rata-rata) | 1,02 | 1,14 | 1,06 |
| Simpangan baku beban kerja (rata-rata) | 0,49 | 0,50 | 0,49 |

Poin pembahasan yang didukung angka di atas:

1. **Kelayakan**: pada dataset contoh kedua metode memenuhi seluruh hard constraint, sehingga perbedaan kualitas ada pada soft constraint.
2. **Kualitas**: GA mencapai total penalti lebih rendah, terutama dari peningkatan pemenuhan preferensi.
3. **Pertukaran (trade-off)**: Greedy sedikit lebih merata dalam pembagian shift malam. Penalti GA lebih rendah karena lebih banyak preferensi terpenuhi,
   bukan karena semua komponen lebih baik. Hasil ini bergantung pada bobot penalti.
4. **Pengaruh parameter**: mutasi 0,1 (nilai awal) menjaga keragaman tetapi membuat konvergensi lebih lambat dan hasil antar-run lebih bervariasi;
   mutasi 0,02 memberi hasil lebih baik dan lebih konsisten pada masalah ini. Hasil ini berlaku untuk dataset contoh.
5. **Biaya**: Greedy berjalan dalam milidetik; GA membutuhkan beberapa detik sampai belasan detik per run.
6. **Batas generalisasi**: hanya satu dataset dan satu set bobot yang diuji. Kesimpulan tentang algoritma yang "lebih baik" secara umum memerlukan
   percobaan pada dataset lain (jumlah karyawan, kebutuhan, dan ketersediaan yang bervariasi).

---

## 8. Kerangka presentasi (10 slide)

1. **Judul dan latar belakang**: masalah penjadwalan shift dan mengapa dikerjakan otomatis.
2. **Rumusan masalah dan data**: 15 karyawan, 7 hari, 3 shift, kebutuhan 5/4/3.
3. **Hard vs soft constraint**: tabel pada bagian 2.2.
4. **Representasi kromosom**: matriks 15 x 7 dengan contoh.
5. **Fungsi fitness**: rumus penalti dan alasan hard constraint diprioritaskan.
6. **Alur Genetic Algorithm**: diagram alur bagian 4.1.
7. **Operator**: tournament, uniform crossover, random reset mutation, elitism, repair (satu contoh kecil tiap operator).
8. **Greedy Algorithm**: pseudo-code dan keterbatasannya.
9. **Hasil**: tabel bagian 7, kurva konvergensi, dan grafik perbandingan dari aplikasi.
10. **Kesimpulan dan saran**: temuan, trade-off, keterbatasan, pengembangan lanjutan.

Saran demo langsung: tunjukkan Dashboard → Mulai Optimasi → Hasil Optimasi → Analisis Perbandingan, lalu ubah kebutuhan shift
atau batas jam kerja dan jalankan ulang untuk memperlihatkan bahwa aplikasi benar-benar menghitung ulang.

---

## 9. Pertanyaan yang mungkin diajukan dan jawaban singkat

**Mengapa memakai repair, bukan hanya penalti?**
Dengan penalti saja, GA harus menemukan jadwal sah dari ruang pencarian yang sangat luas (4^105 kemungkinan) padahal sebagian besar tidak sah.
Repair mempersempit pencarian ke jadwal sah sehingga evolusi fokus pada kualitas soft constraint. Penalti tetap dipertahankan sebagai
pengaman bila repair gagal (mis. data tidak cukup).

**Apakah GA menjamin solusi terbaik?**
Tidak. GA adalah metode heuristik stokastik: menghasilkan solusi baik tetapi tanpa jaminan optimum global, dan hasilnya dapat berbeda antar-run.

**Mengapa Greedy tetap berguna?**
Cepat, deterministik, mudah dijelaskan, dan menjadi pembanding dasar. Bila Greedy sudah cukup baik untuk kebutuhan, biaya komputasi GA mungkin tidak sepadan.

**Mengapa varians, bukan selisih maksimum-minimum, untuk pemerataan?**
Varians memakai seluruh karyawan dan menghukum ketimpangan besar lebih berat; selisih maks-min hanya dipengaruhi dua orang.

**Bagaimana memastikan jadwal tidak melanggar aturan?**
Setiap jadwal divalidasi ulang oleh `validate_schedule` pada halaman hasil, dan tes otomatis memeriksa tiap aturan secara terpisah.

---

## 10. Daftar istilah

| Istilah | Arti |
|---|---|
| Kromosom / individu | Satu kandidat jadwal lengkap (matriks 15 x 7) |
| Gen | Satu sel matriks: shift seorang karyawan pada satu hari |
| Populasi | Kumpulan kromosom pada satu generasi |
| Fitness | Ukuran kebaikan jadwal; di sini `1 / (1 + total penalti)` |
| Seleksi | Pemilihan orang tua untuk membentuk generasi berikutnya |
| Crossover | Penggabungan gen dua orang tua menjadi anak |
| Mutasi | Perubahan acak kecil pada gen untuk menjaga keragaman |
| Elitism | Mempertahankan individu terbaik tanpa perubahan |
| Repair | Perbaikan kromosom yang melanggar aturan |
| Hard constraint | Aturan wajib yang tidak boleh dilanggar |
| Soft constraint | Preferensi yang dioptimalkan sebisa mungkin |
| Greedy | Strategi yang memilih opsi terbaik pada setiap langkah tanpa meninjau ulang |
