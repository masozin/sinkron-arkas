# Aplikasi Sinkron MySchool — ARKAS & Dapodik

Aplikasi kecil berisi dua agen sinkron untuk myschool:

- **ARKAS → Kelola BOS**: menyinkronkan data ARKAS (kertas kerja,
  BKU, referensi) ke fitur **Kelola BOS** di myschool.
- **Dapodik ↔ MySchool**: menarik data pokok Dapodik (sekolah, GTK,
  siswa, rombel, pembelajaran) lewat WebService Dapodik ke myschool,
  dan mengirim nilai rapor FINAL dari MySchool kembali ke Dapodik.

Tersedia dua cara menjalankan: lewat jendela (UI, dua tab) atau
baris perintah (CLI). Keduanya memakai mesin yang sama.

## Isi folder

| Berkas | Isi |
| --- | --- |
| `sinkron.py` | Mesin sinkron ARKAS (agen v4.2): membaca database ARKAS secara read-only dan mengirimkannya ke API myschool, per batch, dengan cek delta (tabel yang tidak berubah dilewati). |
| `sinkron_dapodik.py` | Mesin sinkron Dapodik (hanya pustaka standar Python): perintah `tes`, `tarik`, `sinkron`, `kirim-nilai`, `cek-nilai` lewat WebService Dapodik (port 5774). |
| `sinkron_ui.py` | Jendela UI (CustomTkinter) dua tab — ARKAS dan Dapodik — untuk menjalankan kedua mesin tanpa baris perintah. |
| `agen_main.py` + `sinkron_myschool.spec` + `installer.iss` + `bangun_installer.bat` | Bahan pembuat installer Windows: PyInstaller membungkus aplikasi menjadi `SinkronMySchool.exe` + `sinkron-agen.exe`, Inno Setup membungkusnya menjadi `SinkronMySchool-Setup.exe`. |
| `.env.contoh` | Contoh berkas `.env` untuk konfigurasi agen Dapodik saat dijalankan lewat CLI (salin menjadi `.env`). |
| `requirements.txt` | Daftar paket Python yang dibutuhkan. |
| `settings.json` | Dibuat otomatis oleh UI saat pertama dijalankan: path database + URL & token per tujuan + isian tab Dapodik. Token tersimpan **terenkripsi DPAPI Windows** (hanya bisa dibuka akun Windows yang sama di komputer yang sama). **Tetap jangan dibagikan, jangan di-commit** (sudah masuk `.gitignore`). |

## Syarat

- Windows dengan **Python 3.11** (perintah `py -3.11`). Paket
  `sqlcipher3` hanya menyediakan roda Windows untuk Python 3.10/3.11,
  jadi versi Python yang lebih baru tidak bisa dipakai.
- Pasang paket sekali saja:

  ```
  py -3.11 -m pip install -r requirements.txt
  ```

## Menjalankan lewat UI

```
py -3.11 sinkron_ui.py
```

1. **Database ARKAS** — otomatis terisi lokasi kerja ARKAS
   (`%APPDATA%\Arkas\arkas.db`) bila ada; tombol **Pilih…** untuk
   memilih berkas lain.
2. **Kata sandi database** — bawaan: diketik setiap kali dan tidak
   disimpan. Bila kotak **Simpan (terenkripsi)** dicentang, kata
   sandi disimpan terenkripsi DPAPI (terikat akun Windows di
   komputer ini) dan terisi otomatis pada kunjungan berikutnya.
3. **Tujuan** — *Hosting* (`https://myschool.ozinsq.my.id`) atau
   *Lokal* (`http://127.0.0.1:8000`). URL dan token tersimpan
   terpisah untuk tiap tujuan, jadi beralih tujuan tidak perlu
   mengetik ulang.
4. Centang **Sinkron penuh** hanya bila ingin mengirim ulang semua
   tabel (bawaan: sinkron delta — yang berubah saja).
5. Klik **Mulai Sinkron**; keluaran agen tampil baris demi baris di
   panel catatan.

Token sinkron dibuat di sisi myschool (perintah `php artisan
bos:token <id-sekolah>` di lokal, atau lewat SQL phpMyAdmin untuk
hosting — lihat panduan sinkron hosting Kelola BOS).

### Tab Dapodik

Tujuan MySchool (URL + token) memakai isian tab ARKAS — atur di
sana, tab Dapodik tinggal memakai. Isian khusus tab ini: host &
port WebService Dapodik (bawaan `127.0.0.1:5774`), token Dapodik
(dari aplikasi Dapodik, menu Pengaturan → WebService), NPSN,
semester Dapodik (mis. `20261`), dan KKM Kognitif untuk kirim
nilai. Tombol-tombolnya:

1. **Tes Koneksi** — memastikan WebService Dapodik menjawab.
2. **Tarik Data** — mengunduh data Dapodik sebagai berkas JSON di
   folder `data/` (tanpa mengubah apa pun).
3. **Sinkron** — menerapkan data tarikan ke MySchool (catatan:
   centang **Simulasi / kering** membuatnya sama seperti Tarik).
4. **Kirim Nilai** — mengirim nilai rapor FINAL dari MySchool ke
   Dapodik (matev lalu nilai per siswa). **Saringan rombel**
   membatasi ke satu rombel; kosongkan untuk semua rombel.
   Centang **Simulasi / kering** untuk hanya melihat paketnya.
5. **Cek Nilai** — membaca balik matev rapor semester ini dari
   Dapodik, lengkap dengan nama rombel & pembelajarannya.

## Menjalankan lewat CLI

```
set ARKAS_PASSWORD=<kata sandi database ARKAS>
set BOS_TOKEN=<token sinkron>
py -3.11 sinkron.py --db C:\Users\SDN01_TTR\AppData\Roaming\Arkas\arkas.db --url https://myschool.ozinsq.my.id
```

Pilihan lain: `--penuh` (abaikan cek delta), `--tabel kas-umum,rapbs`
(batasi tabel). Variabel `ARKAS_DB`, `BOS_API_URL` juga bisa dipakai
sebagai bawaan `--db` / `--url`.

Agen Dapodik lewat CLI (konfigurasi di berkas `.env` — lihat
`.env.contoh`; variabel lingkungan menimpa `.env`):

```
py -3.11 sinkron_dapodik.py tes
py -3.11 sinkron_dapodik.py tarik
py -3.11 sinkron_dapodik.py sinkron
py -3.11 sinkron_dapodik.py kirim-nilai
py -3.11 sinkron_dapodik.py kirim-nilai --rombel "Kelas 1a"
py -3.11 sinkron_dapodik.py cek-nilai
```

## Membangun installer (Windows)

Untuk menyebar aplikasi ke komputer yang tidak memasang Python:

1. Pasang **Inno Setup 6** (gratis) dari https://jrsoftware.org/isdl.php
2. Jalankan **`bangun_installer.bat`** — ia memasang PyInstaller,
   membungkus aplikasi, lalu membuat installer.
3. Hasilnya **`Output\SinkronMySchool-Setup.exe`**: berkas inilah
   yang dibagikan. Pemasangannya per-pengguna (tanpa hak admin) ke
   `%LOCALAPPDATA%\Programs\SinkronMySchool`, dengan ikon di Start
   Menu (+ desktop bila dipilih), dan bisa dicopot dari Pengaturan
   Windows → Aplikasi.

Catatan bentuk terpasang:

- Pengaturan tersimpan di `%APPDATA%\SinkronMySchool\settings.json`
  (bukan lagi di folder program) — jadi saat pertama memakai versi
  installer, isian & token perlu diisi sekali lagi; pencopotan
  aplikasi tidak menghapus pengaturan ini.
- Folder `data/` hasil Tarik Data berada di folder program.
- Saat pertama dijalankan di komputer baru, Windows SmartScreen
  mungkin menampilkan peringatan karena berkas tidak bertanda
  tangan digital — klik *Info selengkapnya → Tetap jalankan*.
- Tanpa Inno Setup pun langkah PyInstaller menghasilkan program
  portabel di `dist\SinkronMySchool\` (seluruh folder disalin,
  `SinkronMySchool.exe` langsung jalan).

## Alur perbaikan (repo)

Repo ini berdiri sendiri supaya perbaikan berjalan seperti myschool:
perubahan dikirim sebagai patch, diterapkan dengan `git am`, lalu
digabung ke `main`. Berkas `settings.json`, database `*.db`, dan
`__pycache__` tidak ikut ter-commit.
