PANDUAN INSTALASI DAN PENGGUNAAN
Smart Shift Scheduler
Implementasi Algoritma Genetika untuk Optimasi Penjadwalan Shift Karyawan dengan Membandingkan Greedy Algorithm
Desember 2026
Isi panduan.  Cara menjalankan aplikasi di Windows (Bagian 3), cara menjalankannya di cloud bila komputer Anda memblokir instalasi (Bagian 4), cara memakai tiap halaman (Bagian 5), serta daftar pesan error dan solusinya (Bagian 7).

1. Tentang aplikasi
Smart Shift Scheduler menyusun jadwal shift karyawan selama 7 hari secara otomatis. Aplikasi menjalankan dua algoritma, Genetic Algorithm (GA) dan Greedy Algorithm, pada data dan aturan yang sama, lalu membandingkan hasilnya dengan fungsi objektif yang sama.
•	Data contoh: 15 karyawan, 3 shift per hari (Pagi 07.00-15.00, Siang 15.00-23.00, Malam 23.00-07.00) dengan kebutuhan 5, 4, dan 3 karyawan.
•	Lima halaman: Dashboard, Data Karyawan, Pengaturan Shift, Hasil Optimasi, dan Analisis Perbandingan.
•	Ekspor: jadwal dan laporan perbandingan dapat diunduh sebagai CSV atau Excel.
2. Yang Anda butuhkan
Kebutuhan	Keterangan
Berkas proyek	smart-shift-scheduler.zip (berisi kode, dataset contoh, tes, dan dokumentasi).
Python	Versi 3.10 atau lebih baru. Tes otomatis dijalankan pada Python 3.13; aplikasinya juga terbukti berjalan pada Python 3.14 (di Codespaces).
Browser	Chrome, Edge, atau browser modern lain.
Internet	Diperlukan saat memasang paket (beberapa menit). Setelah terpasang, aplikasi dapat dijalankan di komputer sendiri tanpa internet. Cara B (cloud) memerlukan internet selama dipakai.

Ada dua cara menjalankan aplikasi. Pilih salah satu:
	Cara A: di komputer sendiri (Windows)	Cara B: di cloud (GitHub Codespaces)
Cocok untuk	Pemakaian sehari-hari dan presentasi tanpa internet.	Komputer yang memblokir instalasi (lihat Bagian 7) atau tidak bisa memasang Python.
Yang diperlukan	Python terpasang, hak untuk menjalankan paket Python.	Akun GitHub gratis dan internet.
Risiko	Dapat terblokir kebijakan keamanan Windows (pesan Application Control policy).	Kuota gratis bulanan terbatas; hentikan Codespace setelah selesai.

3. Cara A: menjalankan di Windows
Langkah 1. Pasang Python
•	Unduh Python dari https://www.python.org/downloads/ lalu jalankan installernya.
•	Di layar pertama installer, centang "Add python.exe to PATH" sebelum menekan Install Now.
•	Setelah selesai, tutup PowerShell lalu buka lagi agar pengaturan PATH terbaca, kemudian cek:
py --version

Hasilnya harus berupa nomor versi, misalnya Python 3.13.x. Jika muncul pesan Python was not found ... Microsoft Store, Python belum terpasang atau belum masuk PATH; ulangi langkah ini.
Langkah 2. Ekstrak berkas dan buka PowerShell di folder proyek
•	Klik kanan smart-shift-scheduler.zip, pilih Extract All.
•	Buka PowerShell biasa (bukan Run as administrator) lalu masuk ke folder hasil ekstraksi. Tanda kutip wajib bila nama folder mengandung spasi. Ganti jalurnya sesuai lokasi Anda:
cd "D:\Semester 3\Algoritma Genetika\Projek\smart-shift-scheduler"
dir app.py

Perintah dir app.py harus menampilkan berkas app.py. Jika muncul cannot find, Anda belum berada di folder yang benar.
Cara cepat.  Buka folder proyek di File Explorer, klik kolom alamat di bagian atas, ketik powershell, lalu tekan Enter. PowerShell akan terbuka langsung di folder itu.

Langkah 3. Buat environment dan pasang paket (sekali saja)
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

Perintah kedua memasang Streamlit, pandas, NumPy, Matplotlib, openpyxl, dan pytest. Prosesnya memakan beberapa menit. Perintah ini memanggil python.exe langsung tanpa "mengaktifkan" environment, sehingga terhindar dari pesan running scripts is disabled on this system yang sering muncul di PowerShell.
Langkah 4. Jalankan aplikasi
Jalankan perintah di bawah. Browser terbuka otomatis di http://localhost:8501; jika tidak, buka alamat itu sendiri. Untuk menghentikan aplikasi, tekan Ctrl+C di PowerShell.
.venv\Scripts\python.exe -m streamlit run app.py

Menjalankan lagi di lain waktu.  Langkah 1 sampai 3 tidak perlu diulang. Buka PowerShell di folder proyek dan jalankan hanya perintah Langkah 4.

4. Cara B: menjalankan di GitHub Codespaces
Gunakan cara ini jika Cara A terblokir. Aplikasi berjalan di server GitHub, dan Anda mengaksesnya lewat browser, sehingga kebijakan keamanan komputer Anda tidak berpengaruh.
Perhatikan terminalnya.  Semua perintah di Bagian 4 diketik di terminal di dalam browser (prompt mirip /workspaces/codespaces-blank $), bukan di Command Prompt atau PowerShell Windows (prompt C:\Users\nama>). Mengetiknya di Windows menghasilkan pesan 'unzip' is not recognized.

Langkah 1. Buka Codespaces
•	Buka https://github.com/codespaces, masuk (atau buat akun gratis), lalu pilih template Blank.
•	Tunggu sampai muncul editor mirip VS Code di dalam halaman browser. Tulisan "Opening Remote..." di pojok kiri bawah harus hilang dan panel Terminal menampilkan prompt.
Langkah 2. Unggah proyek
•	Seret smart-shift-scheduler.zip dari komputer Anda ke panel Explorer di sisi kiri editor. Gunakan zip asli, bukan folder yang berisi .venv.
•	Peringatan "The file is not displayed in the text editor because it is either binary..." normal untuk berkas zip. Abaikan, jangan klik Open Anyway.
Langkah 3. Ekstrak dan pasang paket
Klik di panel Terminal bagian bawah editor, lalu jalankan:
unzip smart-shift-scheduler.zip
cd smart-shift-scheduler
pip install -r requirements.txt

Jika unzip tidak tersedia, ganti baris pertama dengan python -m zipfile -e smart-shift-scheduler.zip .. Tunggu sampai prompt $ muncul kembali setelah pip install.
Langkah 4. Jalankan dan buka aplikasi
streamlit run app.py

•	Buka tab Ports di sebelah Terminal, lalu klik ikon globe (Open in Browser) pada baris port 8501. Notifikasi Open in Browser di pojok kanan bawah juga dapat dipakai.
•	Abaikan "External URL" di terminal; alamat itu tidak dapat dibuka dari komputer Anda.
•	Jangan tekan Ctrl+C selama aplikasi dipakai, karena itu menghentikannya.
Jika muncul "HTTP ERROR 502"
Artinya gerbang Codespaces tidak berhasil menjangkau aplikasi. Hentikan aplikasi dengan Ctrl+C, jalankan ulang dengan alamat dan port yang dinyatakan eksplisit, lalu muat ulang halamannya:
streamlit run app.py --server.address 0.0.0.0 --server.port 8501

Setelah selesai
•	Buka https://github.com/codespaces dan hentikan (Stop) Codespace Anda agar kuota gratis bulanan tidak terpakai terus. Angka kuota terbaru ada di halaman GitHub.
•	Untuk menjalankan lagi, buka Codespace yang sama, lalu di terminalnya jalankan cd smart-shift-scheduler dan streamlit run app.py. Jika streamlit tidak dikenali, ulangi pip install -r requirements.txt.
5. Cara memakai aplikasi
Menu navigasi ada di sisi kiri halaman. Alur umumnya: periksa data dan pengaturan, jalankan optimasi dari Dashboard, lalu lihat hasil dan perbandingannya.
5.1 Dashboard dan menjalankan optimasi
 
Gambar 1. Dashboard: ringkasan konfigurasi, pemeriksaan kapasitas, parameter GA, dan tombol Mulai Optimasi.
•	Bagian atas menampilkan jumlah karyawan, jumlah shift per hari, periode jadwal, dan total kebutuhan.
•	Pesan hijau Kapasitas cukup: ... berarti data dan aturan memungkinkan semua kebutuhan terpenuhi. Pesan kuning berarti kebutuhan tidak mungkin terpenuhi dan menjelaskan penyebabnya.
•	Atur parameter GA bila perlu, lalu klik Mulai Optimasi. Bilah progres menampilkan generasi dan penalti terbaik. Setelah selesai, halaman Hasil Optimasi terbuka otomatis.
Parameter	Nilai awal	Fungsi
Ukuran populasi	50	Jumlah jadwal (kromosom) pada setiap generasi.
Jumlah generasi	100	Berapa kali populasi dievolusikan.
Ukuran turnamen	3	Jumlah peserta pada setiap Tournament Selection.
Crossover rate	0,8	Peluang dua orang tua disilangkan (Uniform Crossover).
Mutation rate	0,1	Peluang tiap sel jadwal diacak ulang (Random Reset Mutation).
Elitism	2	Jumlah individu terbaik yang dipertahankan tanpa perubahan.
Seed acak	42	Seed yang sama menghasilkan hasil GA yang sama.
Jumlah run GA	1	Bila lebih dari 1, GA dijalankan berulang dengan seed berbeda untuk menilai konsistensi. Jadwal yang ditampilkan adalah run pertama.

Catatan hasil percobaan.  Pada dataset contoh (10 run, seed 1-10), mutation rate 0,02 menghasilkan total penalti rata-rata 29,93, dibanding 38,30 pada nilai awal 0,1. Nilai awal tetap 0,1 sesuai spesifikasi; ubah di Dashboard bila ingin mencoba.

5.2 Hasil Optimasi
•	Tab Genetic Algorithm dan Greedy Algorithm menampilkan jadwal masing-masing. Warna: oranye = Pagi, hijau = Siang, biru = Malam, abu-abu = Libur.
•	Empat angka di atas jadwal: nilai fitness, total penalti, jumlah pelanggaran hard constraint, dan waktu komputasi. Kotak hijau Jadwal valid berarti seluruh aturan wajib terpenuhi.
•	Tombol Unduh jadwal (CSV) dan (Excel) menyimpan jadwal. Panel di bawah tabel berisi pemenuhan kebutuhan per shift, ringkasan per karyawan, rincian penalti, heatmap, dan kurva konvergensi (khusus GA).
 
Gambar 2. Hasil Optimasi: jadwal Genetic Algorithm (karyawan = baris, hari = kolom).
5.3 Analisis Perbandingan
 
Gambar 3. Tabel perbandingan 10 metrik dan kesimpulan otomatis.
•	Kolom Lebih baik menunjukkan algoritma yang unggul pada tiap metrik. Kesimpulan otomatis dibuat dari angka hasil Anda, jadi ikut berubah bila data atau parameter berubah.
•	Hasil GA bisa berbeda antar-run. Gunakan Jumlah run GA di Dashboard untuk melihat rata-rata dan sebarannya.
•	Di bawah tabel ada grafik perbandingan, rincian penalti berbobot, dan tombol ekspor (Gambar 4). Tombol Unduh laporan lengkap (Excel) menghasilkan satu berkas berisi kedua jadwal, ringkasan per karyawan, dan tabel perbandingan; Unduh tabel perbandingan (CSV) menyimpan tabelnya saja.
 
Gambar 4. Grafik perbandingan, rincian penalti, dan tombol ekspor laporan.
5.4 Data Karyawan
•	Daftar: melihat seluruh karyawan dan matriks ketersediaan per hari.
•	Tambah: isi nama, keterampilan (Junior, Menengah, Senior), shift favorit, shift yang dihindari, dan hari tidak tersedia. ID dibuat otomatis.
•	Ubah dan Hapus: pilih karyawan, ubah isiannya, atau centang konfirmasi lalu hapus.
•	Impor / Simpan: unduh CSV, impor CSV (kolom name wajib ada; hari tidak tersedia ditulis Senin;Jumat), atau Simpan ke data/employees.csv.
Perhatian.  Perubahan data hanya tersimpan selama sesi browser dan hilang saat halaman dimuat ulang. Tombol Simpan ke data/employees.csv menimpa berkas contoh, jadi simpan salinan dataset awal bila masih diperlukan.

5.5 Pengaturan Shift
•	Ubah jam mulai dan selesai tiap shift, kebutuhan karyawan per hari, dan minimal karyawan senior.
•	Atur jam kerja maksimal per minggu (awal 48 jam) dan istirahat minimal antar shift (awal 11 jam). Aturan shift malam tidak boleh langsung disusul shift pagi selalu aktif.
•	Bobot penalti ada di panel Bobot penalti (lanjutan). Klik Simpan pengaturan agar perubahan berlaku.
•	Setelah data atau pengaturan berubah, hasil lama ditandai usang. Jalankan optimasi lagi dari Dashboard.
6. Menjalankan tes (opsional)
Tes memastikan setiap aturan, algoritma, halaman aplikasi, dan ekspor berfungsi. Hasil yang benar adalah 55 passed.
Windows (Cara A), dari folder proyek:
.venv\Scripts\python.exe -m pytest -q

Codespaces (Cara B), dari folder smart-shift-scheduler:
python -m pytest -q

7. Pemecahan masalah
Pesan / gejala	Penyebab	Solusi
'streamlit' is not recognized	Paket belum terpasang, atau perintah dijalankan tanpa environment proyek.	Pastikan Langkah 3 selesai, lalu jalankan .venv\Scripts\python.exe -m streamlit run app.py.
Python was not found; run without arguments to install from the Microsoft Store	Python belum terpasang atau belum masuk PATH (ini jalan pintas Microsoft Store).	Pasang Python dengan opsi Add python.exe to PATH, tutup dan buka lagi PowerShell, cek py --version.
running scripts is disabled on this system	PowerShell menolak skrip aktivasi environment.	Jangan aktifkan environment; gunakan .venv\Scripts\python.exe -m ... seperti pada panduan ini.
'unzip' is not recognized atau The system cannot find the path specified dengan prompt C:\Users\...>	Perintah Cara B diketik di Command Prompt Windows.	Ketik di terminal di dalam browser (Codespaces); prompt-nya /workspaces/... $.
ModuleNotFoundError: No module named 'algorithms'	Terminal tidak berada di folder proyek.	Masuk ke folder yang berisi app.py (cd ke folder itu), lalu ulangi perintah.
ImportError: DLL load failed while importing tslib: An Application Control policy has blocked this file	Kebijakan keamanan Windows (Smart App Control, atau aturan kampus/organisasi) memblokir berkas pandas. Mengganti versi pandas tidak menyelesaikannya pada kasus yang diuji.	Cek Settings > Privacy & security > Windows Security > App & browser control > Smart App Control settings. Mematikannya biasanya tidak dapat dibatalkan tanpa mengatur ulang Windows; pada komputer yang dikelola organisasi pengaturan ini tidak dapat diubah. Alternatif: gunakan Cara B atau komputer lain.
HTTP ERROR 502 di Codespaces	Gerbang Codespaces tidak menjangkau aplikasi (aplikasi berhenti atau tidak terjangkau).	Jalankan ulang dengan streamlit run app.py --server.address 0.0.0.0 --server.port 8501, lalu muat ulang.
Port 8501 sedang dipakai	Aplikasi lain atau salinan lama masih berjalan.	Tambahkan --server.port 8502 pada perintah streamlit run.
Optimasi terasa lama	GA dengan populasi 50 dan 100 generasi membutuhkan beberapa detik sampai belasan detik per run.	Kurangi ukuran populasi, jumlah generasi, atau jumlah run GA di Dashboard.
Peringatan Kapasitas maksimum ... lebih kecil daripada kebutuhan ...	Data dan aturan tidak memungkinkan semua kebutuhan terpenuhi.	Naikkan batas jam mingguan, tambah karyawan, atau kurangi kebutuhan shift.
Peringatan Data karyawan atau pengaturan shift telah berubah sejak optimasi terakhir	Hasil optimasi dibuat dari data lama.	Jalankan ulang optimasi dari Dashboard.
Perubahan data hilang setelah halaman dimuat ulang	Data disimpan di sesi browser.	Unduh CSV atau gunakan Simpan ke data/employees.csv.

8. Isi folder proyek
Lokasi	Isi
app.py	Antarmuka Streamlit (tampilan dan alur saja).
algorithms/	genetic_algorithm.py, greedy_algorithm.py, fitness.py (fungsi objektif bersama), operators.py.
simulation/	scheduler.py (model data dan konfigurasi), validation.py (hard constraint, validasi, repair).
data/	employees.csv (15 karyawan contoh), shift_requirements.csv (3 shift dan kebutuhan).
visualization/	charts.py (grafik Matplotlib), schedule_view.py (tabel jadwal, perbandingan, ekspor).
tests/	55 tes otomatis (validasi, Greedy, GA, aplikasi).
docs/	PENJELASAN_ALGORITMA.md: penjelasan cara kerja algoritma untuk laporan dan presentasi.
README.md	Ringkasan instalasi, penggunaan, dan hasil percobaan.


