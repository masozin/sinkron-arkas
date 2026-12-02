"""Antarmuka (UI) aplikasi sinkron MySchool: ARKAS & Dapodik.

Satu jendela tiga tab untuk menjalankan agen tanpa baris perintah:

- Tab ARKAS menjalankan sinkron.py dan tab Dapodik menjalankan
  sinkron_dapodik.py (tes koneksi WebService Dapodik, tarik data,
  sinkron data pokok ke MySchool, kirim nilai rapor FINAL ke
  Dapodik, cek matev). Kedua tab ramping: tinggal pilihan tujuan
  (Lokal / Hosting) dan tombol aksinya.
- Tab Pengaturan menampung semua isian: URL + token MySchool per
  profil tujuan (Lokal & Hosting), koneksi WebService Dapodik
  (host, port, token, NPSN, semester, KKM), dan database ARKAS.
- Di tab Dapodik ada tab hasil: Log, PTK, Rombel, Siswa, Pengampu,
  Hanya di MySchool, Lainnya. Sesudah sinkron, entitas yang belum
  ada / tak cocok tampil per tab dengan dropdown keputusan —
  operator memilih Buat baru dari data Dapodik, memasangkan ke
  record MySchool yang ada, atau melewatinya — lalu menekan
  Terapkan Pilihan (perintah agen 'pasangkan'), kemudian sinkron
  ulang agar turunannya ikut teradopsi. Tab Hanya di MySchool
  adalah daftar informasi arah sebaliknya: record MySchool yang
  tidak ada di data Dapodik (tanpa tindakan apa pun).

Yang disimpan (settings.json di folder ini): path database, tujuan
terakhir, URL + token per tujuan, dan isian tab Dapodik (host, port,
token Dapodik, NPSN, semester, KKM). Token selalu disimpan
TERENKRIPSI dengan DPAPI Windows (terikat akun Windows di komputer
ini — berkas yang disalin ke komputer lain tidak bisa dibuka).
KATA SANDI DATABASE ARKAS hanya disimpan bila kotak "Simpan kata
sandi" dicentang, dan juga terenkripsi DPAPI; bila tidak dicentang
ia tidak pernah menyentuh berkas dan selalu diketik ulang.

Jalankan dengan Python 3.11 di Windows:
    py -3.11 sinkron_ui.py

Dalam bentuk terpasang (installer), pengaturan tersimpan di
%APPDATA%\\SinkronMySchool\\settings.json, dan agen dijalankan
lewat exe pendamping sinkron-agen.exe — bukan berkas .py.
"""

import base64
import ctypes
import json
import os
import re
import subprocess
import sys
import threading

import customtkinter as ctk

URL_AWAL = {
    "hosting": "https://myschool.ozinsq.my.id",
    "lokal": "http://127.0.0.1:8000",
}

NAMA_FILE_PENGATURAN = "settings.json"

DAPODIK_AWAL = {
    "host": "127.0.0.1",
    "port": "5774",
    "token": "",
    "npsn": "",
    "semester": "",
    "kkm": "70",
}


# ── Pengaturan ────────────────────────────────────────────────

def _terpasang():
    """True bila berjalan sebagai exe bundelan PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def _path_pengaturan():
    """Lokasi settings.json. Mode skrip: di folder berkas ini.
    Mode terpasang (exe): %APPDATA%\\SinkronMySchool — folder
    program tidak selalu boleh ditulis, dan pengaturan harus
    selamat dari pencopotan/pemasangan ulang aplikasi."""
    if _terpasang():
        appdata = os.environ.get("APPDATA")
        if appdata:
            folder = os.path.join(appdata, "SinkronMySchool")
            os.makedirs(folder, exist_ok=True)
            return os.path.join(folder, NAMA_FILE_PENGATURAN)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        NAMA_FILE_PENGATURAN)


def _path_agen():
    """Exe pendamping agen pada mode terpasang; None pada mode
    skrip (agen dijalankan sebagai berkas .py)."""
    if _terpasang():
        return os.path.join(os.path.dirname(sys.executable),
                            "sinkron-agen.exe")
    return None


def _pengaturan_awal():
    return {
        "db_path": "",
        "tujuan": "hosting",
        "tujuan_cfg": {
            nama: {"url": url, "token": ""}
            for nama, url in URL_AWAL.items()
        },
        "dapodik": dict(DAPODIK_AWAL),
        # sandi: kata sandi ARKAS hasil dekripsi (hanya di memori,
        # tidak pernah ditulis apa adanya ke berkas).
        "sandi": "",
        "simpan_sandi": False,
    }


def muat_pengaturan():
    """Baca settings.json; gabung di atas nilai awal supaya kunci
    baru di masa depan tidak membuat berkas lama error."""
    hasil = _pengaturan_awal()
    try:
        with open(_path_pengaturan(), "r", encoding="utf-8") as f:
            tersimpan = json.load(f)
    except (OSError, ValueError):
        return hasil
    if not isinstance(tersimpan, dict):
        return hasil
    hasil["db_path"] = str(tersimpan.get("db_path", "") or "")
    if tersimpan.get("tujuan") in URL_AWAL:
        hasil["tujuan"] = tersimpan["tujuan"]
    cfg = tersimpan.get("tujuan_cfg")
    if isinstance(cfg, dict):
        for nama in URL_AWAL:
            bagian = cfg.get(nama)
            if isinstance(bagian, dict):
                hasil["tujuan_cfg"][nama] = {
                    "url": str(bagian.get("url") or URL_AWAL[nama]),
                    # Token lama tersimpan apa adanya; yang baru
                    # terenkripsi DPAPI — buka_teks menangani keduanya.
                    "token": buka_teks(str(bagian.get("token") or "")),
                }
    dapodik = tersimpan.get("dapodik")
    if isinstance(dapodik, dict):
        for kunci, bawaan in DAPODIK_AWAL.items():
            hasil["dapodik"][kunci] = str(dapodik.get(kunci) or bawaan)
        hasil["dapodik"]["token"] = buka_teks(hasil["dapodik"]["token"])
    hasil["simpan_sandi"] = bool(tersimpan.get("simpan_sandi"))
    sandi_terenkripsi = str(tersimpan.get("sandi_terenkripsi") or "")
    if sandi_terenkripsi:
        hasil["sandi"] = buka_teks(sandi_terenkripsi)
    return hasil


def simpan_pengaturan(pengaturan):
    """Tulis settings.json. Token ditulis TERENKRIPSI DPAPI (bila
    DPAPI tidak tersedia — bukan Windows — token ditulis apa adanya
    seperti perilaku lama). Kata sandi ARKAS hanya ditulis bila
    simpan_sandi aktif, dan hanya dalam bentuk terenkripsi; tanpa
    DPAPI kata sandi tidak disimpan sama sekali."""
    tujuan_cfg = {}
    for nama, bagian in (pengaturan.get("tujuan_cfg") or {}).items():
        bagian = bagian or {}
        token = str(bagian.get("token") or "")
        tujuan_cfg[nama] = {
            "url": str(bagian.get("url") or ""),
            "token": lindungi_teks(token) or token,
        }
    dapodik = dict(pengaturan.get("dapodik") or {})
    if dapodik.get("token"):
        token_d = str(dapodik["token"])
        dapodik["token"] = lindungi_teks(token_d) or token_d
    sandi_terenkripsi = ""
    if pengaturan.get("simpan_sandi"):
        sandi_terenkripsi = lindungi_teks(
            str(pengaturan.get("sandi") or "")) or ""
    data = {
        "db_path": pengaturan.get("db_path", ""),
        "tujuan": pengaturan.get("tujuan", "hosting"),
        "tujuan_cfg": tujuan_cfg,
        "dapodik": dapodik,
        "simpan_sandi": bool(pengaturan.get("simpan_sandi")),
        "sandi_terenkripsi": sandi_terenkripsi,
    }
    with open(_path_pengaturan(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ── Rekap & pasangan (panel penyelesaian) ─────────────────────

def _path_data(nama):
    """Berkas di folder data di samping berkas ini — konvensi yang
    sama dengan agen (rekap-terakhir.json, pasangan.json)."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, nama)


def muat_rekap(path):
    """Baca berkas rekap-terakhir.json yang ditulis agen sesudah
    sinkron. None bila berkas tak ada / rusak / bukan dict."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


LEWATI = "— Lewati —"
BUAT_BARU = "＋ Buat baru dari data Dapodik"


def pasangan_dari_pilihan(daftar):
    """Saring pilihan operator menjadi daftar keputusan siap kirim.

    daftar: list dict {jenis, dapodik_id, aksi, target_id, data}.
    aksi 'pasang' memakai target_id; aksi 'baru' memakai data
    (bahan pembuatan dari rincian sinkron). Pilihan tanpa keduanya
    berarti 'Lewati' dan dibuang dari hasil.
    """
    hasil = []
    for d in daftar:
        if d.get("aksi") == "baru" and d.get("data"):
            hasil.append({"jenis": d["jenis"],
                          "dapodik_id": d["dapodik_id"],
                          "aksi": "baru", "data": d["data"]})
        elif d.get("target_id"):
            hasil.append({"jenis": d["jenis"],
                          "dapodik_id": d["dapodik_id"],
                          "aksi": "pasang",
                          "target_id": d["target_id"]})
    return hasil


# ── Enkripsi DPAPI (Windows) ──────────────────────────────────
#
# DPAPI (Data Protection API) mengenkripsi dengan kunci yang
# diturunkan Windows dari akun pengguna yang sedang masuk: tidak
# ada berkas kunci yang perlu disimpan, dan data terenkripsi hanya
# bisa dibuka oleh akun yang sama di komputer yang sama. Cocok
# untuk menyimpan token & kata sandi aplikasi desktop seperti ini.

_AWALAN_TERENKRIPSI = "dpapi1:"


def _dpapi(data, lindungi):
    """Satu panggilan CryptProtectData / CryptUnprotectData."""
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    blob_masuk = _Blob(len(data),
                       ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_keluar = _Blob()
    fungsi = (ctypes.windll.crypt32.CryptProtectData if lindungi
              else ctypes.windll.crypt32.CryptUnprotectData)
    # 0x1 = CRYPTPROTECT_UI_FORBIDDEN: jangan tampilkan dialog apa pun.
    if not fungsi(ctypes.byref(blob_masuk), None, None, None, None,
                  0x1, ctypes.byref(blob_keluar)):
        raise OSError("Panggilan DPAPI gagal.")
    try:
        return ctypes.string_at(blob_keluar.pbData, blob_keluar.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_keluar.pbData)


def lindungi_teks(teks):
    """Enkripsi teks → 'dpapi1:<base64>'. None bila teks kosong,
    bukan Windows, atau DPAPI gagal (pemanggil memutuskan cadangan:
    token ditulis apa adanya, kata sandi tidak disimpan)."""
    if not teks or os.name != "nt":
        return None
    try:
        hasil = _dpapi(str(teks).encode("utf-8"), True)
    except (OSError, AttributeError):
        return None
    return _AWALAN_TERENKRIPSI + base64.b64encode(hasil).decode("ascii")


def buka_teks(teks):
    """Kebalikan lindungi_teks. Teks tanpa awalan 'dpapi1:' dianggap
    nilai lama yang tersimpan apa adanya dan dikembalikan utuh;
    kegagalan dekripsi (berkas dari komputer/akun lain) → ''."""
    teks = str(teks or "")
    if not teks.startswith(_AWALAN_TERENKRIPSI):
        return teks
    if os.name != "nt":
        return ""
    try:
        mentah = base64.b64decode(teks[len(_AWALAN_TERENKRIPSI):])
        return _dpapi(mentah, False).decode("utf-8")
    except (OSError, AttributeError, ValueError):
        return ""


# ── Perintah & proses ─────────────────────────────────────────

def tampak_seperti_hash(token):
    """Token sinkron asli BUKAN hash SHA-256. Di database myschool
    yang tersimpan memang hash-nya (kolom token_hash, 64 karakter
    heksadesimal) — hash itu tidak bisa dipakai sebagai token,
    karena server akan meng-hash-nya lagi dan hasilnya tidak akan
    pernah cocok (server menjawab 401 'Token sinkron tidak
    dikenal'). Fungsi ini mengenali jebakan itu: tepat 64 karakter
    0-9a-f."""
    return bool(re.fullmatch(r"[0-9a-fA-F]{64}", (token or "").strip()))


def bangun_perintah(cfg):
    """Susun (argv, env) untuk menjalankan sinkron.py.

    cfg: dict dengan kunci db_path, url, token, sandi, penuh.
    Kata sandi & token diteruskan LEWAT ENV, tidak lewat argv
    (argv bisa terlihat di daftar proses).
    """
    folder = os.path.dirname(os.path.abspath(__file__))
    agen = _path_agen()
    if agen:
        argv = [agen, "arkas",
                "--db", cfg["db_path"], "--url", cfg["url"]]
    else:
        argv = [sys.executable, os.path.join(folder, "sinkron.py"),
                "--db", cfg["db_path"], "--url", cfg["url"]]
    if cfg.get("penuh"):
        argv.append("--penuh")
    env = dict(os.environ)
    env["ARKAS_PASSWORD"] = cfg.get("sandi", "")
    env["BOS_TOKEN"] = cfg.get("token", "")
    env["PYTHONUNBUFFERED"] = "1"
    return argv, env


def bangun_perintah_dapodik(cfg):
    """Susun (argv, env) untuk menjalankan sinkron_dapodik.py.

    cfg: dict dengan kunci perintah, host, port, token_dapodik,
    npsn, semester, kkm, url, token_myschool, kering, rombel.
    Semua konfigurasi agen diteruskan LEWAT ENV (variabel lingkungan
    menimpa berkas .env di agen), token tidak lewat argv.
    """
    folder = os.path.dirname(os.path.abspath(__file__))
    agen = _path_agen()
    if agen:
        argv = [agen, "dapodik", cfg["perintah"]]
    else:
        argv = [sys.executable, os.path.join(folder, "sinkron_dapodik.py"),
                cfg["perintah"]]
    if cfg.get("kering"):
        argv.append("--kering")
    if cfg.get("rombel"):
        argv += ["--rombel", cfg["rombel"]]
    env = dict(os.environ)
    env["DAPODIK_HOST"] = cfg.get("host", "") or "127.0.0.1"
    env["DAPODIK_PORT"] = cfg.get("port", "") or "5774"
    env["DAPODIK_TOKEN"] = cfg.get("token_dapodik", "")
    env["DAPODIK_NPSN"] = cfg.get("npsn", "")
    env["SEMESTER_DAPODIK"] = cfg.get("semester", "")
    env["KKM_KOGNITIF"] = cfg.get("kkm", "") or "70"
    env["MYSCHOOL_URL"] = cfg.get("url", "")
    env["MYSCHOOL_TOKEN"] = cfg.get("token_myschool", "")
    if cfg.get("pasangan_json"):
        env["PASANGAN_JSON"] = cfg["pasangan_json"]
    env["PYTHONUNBUFFERED"] = "1"
    return argv, env


def _jalankan_proses(argv, env, on_line, on_selesai):
    """Jalankan satu proses agen di thread terpisah, keluaran
    dialirkan per baris ke on_line(str); di akhir on_selesai(
    kode_keluar) dipanggil sekali. Mengembalikan thread-nya."""
    def _kerja():
        try:
            proc = subprocess.Popen(
                argv, env=env, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, bufsize=1,
            )
        except OSError as e:
            on_line(f"!! Gagal memulai proses: {e}")
            on_selesai(1)
            return
        for baris in proc.stdout:
            on_line(baris.rstrip("\n"))
        on_selesai(proc.wait())

    thread = threading.Thread(target=_kerja, daemon=True)
    thread.start()
    return thread


def jalankan_sinkron(cfg, on_line, on_selesai):
    argv, env = bangun_perintah(cfg)
    return _jalankan_proses(argv, env, on_line, on_selesai)


def jalankan_dapodik(cfg, on_line, on_selesai):
    argv, env = bangun_perintah_dapodik(cfg)
    return _jalankan_proses(argv, env, on_line, on_selesai)


# ── Jendela ───────────────────────────────────────────────────

def _db_bawaan():
    """Path database ARKAS bawaan: %APPDATA%\\Arkas\\arkas.db
    bila berkasnya ada (lokasi kerja aplikasi ARKAS)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        kandidat = os.path.join(appdata, "Arkas", "arkas.db")
        if os.path.isfile(kandidat):
            return kandidat
    return ""


class AplikasiSinkron(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Sinkron MySchool — ARKAS & Dapodik")
        self.geometry("840x720")
        self.minsize(720, 580)

        self.pengaturan = muat_pengaturan()
        self.tujuan_var = ctk.StringVar(
            value=self.pengaturan.get("tujuan", "hosting"))
        self._sedang_jalan = False
        self._dapodik_jalan = False
        # Panel penyelesaian: pilihan pasangan per jenis entitas
        # {jenis: [{dapodik_id, var, peta: {label: id}}]} dan jalur
        # berkas rekap terakhir yang dilaporkan agen.
        self._pilihan = {}
        self._path_rekap = None

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=8, pady=8)
        self.tab_arkas = self.tabview.add("ARKAS")
        self.tab_dapodik = self.tabview.add("Dapodik")
        self.tab_pengaturan = self.tabview.add("Pengaturan")

        self._bangun_arkas(self.tab_arkas)
        self._bangun_dapodik(self.tab_dapodik)
        self._bangun_pengaturan(self.tab_pengaturan)

        # Isi awal dari pengaturan tersimpan / bawaan.
        db = self.pengaturan.get("db_path") or _db_bawaan()
        self.db_var.set(db)
        self.sandi_var.set(self.pengaturan.get("sandi", ""))
        self.simpan_sandi_var.set(bool(self.pengaturan.get("simpan_sandi")))
        for nama in URL_AWAL:
            cfg = self.pengaturan["tujuan_cfg"][nama]
            self.url_vars[nama].set(cfg["url"])
            self.token_vars[nama].set(cfg["token"])
        d = self.pengaturan.get("dapodik", {})
        self.d_host_var.set(d.get("host", "127.0.0.1"))
        self.d_port_var.set(d.get("port", "5774"))
        self.d_token_var.set(d.get("token", ""))
        self.d_npsn_var.set(d.get("npsn", ""))
        self.d_semester_var.set(d.get("semester", ""))
        self.d_kkm_var.set(d.get("kkm", "70"))
        self._tampil_tujuan(self.tujuan_var.get())

        # Hasil sinkron terakhir (bila ada) langsung ditampilkan.
        rekap_lama = muat_rekap(_path_data("rekap-terakhir.json"))
        if rekap_lama:
            self._isi_hasil(rekap_lama)

    # -- potongan bersama: pilihan tujuan --
    def _bingkai_tujuan(self, induk):
        """Radio Lokal/Hosting terikat variabel tujuan yang sama
        untuk kedua tab layanan; URL+token-nya diatur di Pengaturan."""
        bingkai = ctk.CTkFrame(induk, fg_color="transparent")
        ctk.CTkRadioButton(
            bingkai, text="Lokal", variable=self.tujuan_var,
            value="lokal",
            command=lambda: self._tampil_tujuan("lokal"),
        ).pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(
            bingkai, text="Hosting", variable=self.tujuan_var,
            value="hosting",
            command=lambda: self._tampil_tujuan("hosting"),
        ).pack(side="left")
        return bingkai

    # -- tata letak tab ARKAS --
    def _bangun_arkas(self, tab):
        pad = {"padx": 12, "pady": 4}

        ctk.CTkLabel(tab, text="Tujuan MySchool").grid(
            row=0, column=0, sticky="w", **pad)
        self._bingkai_tujuan(tab).grid(row=0, column=1, sticky="w", **pad)
        self.a_tujuan_var = ctk.StringVar(value="—")
        ctk.CTkLabel(tab, textvariable=self.a_tujuan_var).grid(
            row=1, column=1, sticky="w", **pad)

        self.penuh_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            tab, text="Sinkron penuh (abaikan cek delta)",
            variable=self.penuh_var,
        ).grid(row=2, column=1, sticky="w", **pad)

        self.tombol = ctk.CTkButton(
            tab, text="Mulai Sinkron", command=self._mulai)
        self.tombol.grid(row=3, column=1, sticky="w", **pad)

        self.status_var = ctk.StringVar(value="Siap.")
        ctk.CTkLabel(tab, textvariable=self.status_var).grid(
            row=4, column=0, columnspan=3, sticky="w", **pad)

        self.catatan = ctk.CTkTextbox(tab, state="disabled")
        self.catatan.grid(row=5, column=0, columnspan=3,
                          sticky="nsew", padx=12, pady=(4, 12))

        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(5, weight=1)

    # -- tata letak tab Dapodik --
    def _bangun_dapodik(self, tab):
        pad = {"padx": 12, "pady": 4}

        ctk.CTkLabel(tab, text="Tujuan MySchool").grid(
            row=0, column=0, sticky="w", **pad)
        self._bingkai_tujuan(tab).grid(row=0, column=1, sticky="w", **pad)
        self.d_tujuan_var = ctk.StringVar(value="—")
        ctk.CTkLabel(tab, textvariable=self.d_tujuan_var).grid(
            row=0, column=2, sticky="w", **pad)

        ctk.CTkLabel(tab, text="Saringan rombel").grid(
            row=1, column=0, sticky="w", **pad)
        self.d_rombel_var = ctk.StringVar()
        ctk.CTkEntry(tab, textvariable=self.d_rombel_var).grid(
            row=1, column=1, sticky="ew", **pad)
        ctk.CTkLabel(tab, text="(khusus Kirim Nilai; kosong = semua)").grid(
            row=1, column=2, sticky="w", **pad)

        self.d_kering_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            tab, text="Simulasi / kering (Sinkron & Kirim Nilai tidak "
                      "mengirim apa pun)",
            variable=self.d_kering_var,
        ).grid(row=2, column=1, sticky="w", **pad)

        bingkai = ctk.CTkFrame(tab, fg_color="transparent")
        bingkai.grid(row=3, column=0, columnspan=3, sticky="w",
                     padx=12, pady=(8, 4))
        self.tombol_dapodik = []
        for teks, perintah in (
                ("Tes Koneksi", "tes"),
                ("Tarik Data", "tarik"),
                ("Sinkron", "sinkron"),
                ("Kirim Nilai", "kirim-nilai"),
                ("Cek Nilai", "cek-nilai")):
            b = ctk.CTkButton(
                bingkai, text=teks, width=110,
                command=lambda p=perintah: self._mulai_dapodik(p))
            b.pack(side="left", padx=(0, 8))
            self.tombol_dapodik.append(b)

        self.d_status_var = ctk.StringVar(value="Siap.")
        ctk.CTkLabel(tab, textvariable=self.d_status_var).grid(
            row=4, column=0, columnspan=3, sticky="w", **pad)

        # ── Tab hasil: Log + per entitas ──
        self.tab_hasil = ctk.CTkTabview(tab)
        self.tab_hasil.grid(row=5, column=0, columnspan=3,
                            sticky="nsew", padx=12, pady=(4, 4))
        tab_log = self.tab_hasil.add("Log")
        self.d_catatan = ctk.CTkTextbox(tab_log, state="disabled")
        self.d_catatan.pack(fill="both", expand=True)
        self.bingkai_entitas = {}
        for nama_tab, jenis in (("PTK", "ptk"), ("Rombel", "rombel"),
                                ("Siswa", "siswa"), ("Pengampu", "pengampu")):
            bingkai_tab = self.tab_hasil.add(nama_tab)
            gulir = ctk.CTkScrollableFrame(bingkai_tab)
            gulir.pack(fill="both", expand=True)
            self.bingkai_entitas[jenis] = gulir
            ctk.CTkLabel(
                gulir, text="Belum ada hasil sinkron. Jalankan Sinkron "
                            "untuk mengisi tab ini.").pack(
                anchor="w", padx=8, pady=8)
        bingkai_seb = self.tab_hasil.add("Hanya di MySchool")
        gulir_seb = ctk.CTkScrollableFrame(bingkai_seb)
        gulir_seb.pack(fill="both", expand=True)
        self.bingkai_sebaliknya = gulir_seb
        ctk.CTkLabel(
            gulir_seb, text="Belum ada hasil sinkron. Jalankan Sinkron "
                            "untuk mengisi tab ini.").pack(
            anchor="w", padx=8, pady=8)
        tab_lain = self.tab_hasil.add("Lainnya")
        self.lain_catatan = ctk.CTkTextbox(tab_lain, state="disabled")
        self.lain_catatan.pack(fill="both", expand=True)

        bingkai_aksi = ctk.CTkFrame(tab, fg_color="transparent")
        bingkai_aksi.grid(row=6, column=0, columnspan=3, sticky="w",
                          padx=12, pady=(0, 10))
        self.tombol_terapkan = ctk.CTkButton(
            bingkai_aksi, text="Terapkan Pilihan", width=150,
            command=self._terapkan_pasangan)
        self.tombol_terapkan.pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            bingkai_aksi, text="Sinkron Ulang", width=130,
            command=lambda: self._mulai_dapodik("sinkron"),
        ).pack(side="left")
        ctk.CTkLabel(
            bingkai_aksi,
            text="Terapkan memasangkan pilihan di tab PTK / Siswa / "
                 "Rombel / Pengampu ke data MySchool.").pack(
            side="left", padx=(12, 0))

        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(5, weight=1)

    # -- tata letak tab Pengaturan --
    def _bangun_pengaturan(self, tab):
        pad = {"padx": 12, "pady": 4}
        self.url_vars = {}
        self.token_vars = {}
        baris = 0
        for nama, judul in (("lokal", "MySchool Lokal"),
                            ("hosting", "MySchool Hosting")):
            ctk.CTkLabel(tab, text=judul,
                         font=ctk.CTkFont(weight="bold")).grid(
                row=baris, column=0, sticky="w", padx=12, pady=(10, 2))
            baris += 1
            ctk.CTkLabel(tab, text="URL").grid(
                row=baris, column=0, sticky="w", **pad)
            var_url = ctk.StringVar()
            ctk.CTkEntry(tab, textvariable=var_url).grid(
                row=baris, column=1, sticky="ew", **pad)
            self.url_vars[nama] = var_url
            baris += 1
            ctk.CTkLabel(tab, text="Token sinkron").grid(
                row=baris, column=0, sticky="w", **pad)
            var_token = ctk.StringVar()
            ctk.CTkEntry(tab, textvariable=var_token, show="•").grid(
                row=baris, column=1, sticky="ew", **pad)
            self.token_vars[nama] = var_token
            baris += 1

        ctk.CTkLabel(tab, text="WebService Dapodik",
                     font=ctk.CTkFont(weight="bold")).grid(
            row=baris, column=0, sticky="w", padx=12, pady=(10, 2))
        baris += 1
        self.d_host_var = ctk.StringVar()
        self.d_port_var = ctk.StringVar()
        self.d_token_var = ctk.StringVar()
        self.d_npsn_var = ctk.StringVar()
        self.d_semester_var = ctk.StringVar()
        self.d_kkm_var = ctk.StringVar()
        for label, var, samaran, petunjuk in (
                ("Host Dapodik", self.d_host_var, "", ""),
                ("Port", self.d_port_var, "", ""),
                ("Token Dapodik", self.d_token_var, "•",
                 "(dari menu WebService Dapodik)"),
                ("NPSN", self.d_npsn_var, "", ""),
                ("Semester Dapodik", self.d_semester_var, "", "(mis. 20261)"),
                ("KKM Kognitif", self.d_kkm_var, "", "(untuk Kirim Nilai)")):
            ctk.CTkLabel(tab, text=label).grid(
                row=baris, column=0, sticky="w", **pad)
            ctk.CTkEntry(tab, textvariable=var, show=samaran).grid(
                row=baris, column=1, sticky="ew", **pad)
            if petunjuk:
                ctk.CTkLabel(tab, text=petunjuk).grid(
                    row=baris, column=2, sticky="w", **pad)
            baris += 1

        ctk.CTkLabel(tab, text="ARKAS",
                     font=ctk.CTkFont(weight="bold")).grid(
            row=baris, column=0, sticky="w", padx=12, pady=(10, 2))
        baris += 1
        ctk.CTkLabel(tab, text="Database ARKAS").grid(
            row=baris, column=0, sticky="w", **pad)
        self.db_var = ctk.StringVar()
        ctk.CTkEntry(tab, textvariable=self.db_var).grid(
            row=baris, column=1, sticky="ew", **pad)
        ctk.CTkButton(tab, text="Pilih…", width=80,
                      command=self._pilih_db).grid(row=baris, column=2, **pad)
        baris += 1
        ctk.CTkLabel(tab, text="Kata sandi database").grid(
            row=baris, column=0, sticky="w", **pad)
        self.sandi_var = ctk.StringVar()
        ctk.CTkEntry(tab, textvariable=self.sandi_var, show="•").grid(
            row=baris, column=1, sticky="ew", **pad)
        self.simpan_sandi_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            tab, text="Simpan (terenkripsi)", variable=self.simpan_sandi_var,
        ).grid(row=baris, column=2, sticky="w", **pad)
        baris += 1

        ctk.CTkButton(tab, text="Simpan Pengaturan",
                      command=self._simpan_dari_pengaturan).grid(
            row=baris, column=1, sticky="w", padx=12, pady=(12, 4))
        tab.grid_columnconfigure(1, weight=1)

    # -- interaksi bersama --
    def _pilih_db(self):
        from tkinter import filedialog
        terpilih = filedialog.askopenfilename(
            title="Pilih database ARKAS",
            filetypes=[("Database ARKAS", "*.db"), ("Semua berkas", "*.*")],
        )
        if terpilih:
            self.db_var.set(terpilih)

    def _tampil_tujuan(self, nama):
        url = self.url_vars[nama].get().strip() or URL_AWAL[nama]
        teks = f"{nama.capitalize()} — {url}"
        self.a_tujuan_var.set(teks)
        self.d_tujuan_var.set(teks)

    def _profil_aktif(self):
        """(url, token) profil tujuan yang sedang dipilih."""
        nama = self.tujuan_var.get()
        return (self.url_vars[nama].get().strip(),
                self.token_vars[nama].get().strip())

    def _simpan_dari_pengaturan(self):
        self._simpan_isian()
        self._tampil_tujuan(self.tujuan_var.get())
        self.d_status_var.set("Pengaturan tersimpan.")
        self.status_var.set("Pengaturan tersimpan.")

    def _simpan_isian(self):
        """Salin isian Pengaturan ke struktur pengaturan (per
        tujuan terpisah) dan simpan ke settings.json."""
        for nama in URL_AWAL:
            self.pengaturan["tujuan_cfg"][nama] = {
                "url": self.url_vars[nama].get().strip(),
                "token": self.token_vars[nama].get().strip(),
            }
        self.pengaturan["db_path"] = self.db_var.get().strip()
        self.pengaturan["tujuan"] = self.tujuan_var.get()
        # Kata sandi hanya disimpan (terenkripsi) bila kotaknya
        # dicentang; selain itu dibersihkan dari pengaturan.
        self.pengaturan["simpan_sandi"] = bool(self.simpan_sandi_var.get())
        self.pengaturan["sandi"] = (
            self.sandi_var.get() if self.simpan_sandi_var.get() else "")
        self.pengaturan["dapodik"] = {
            "host": self.d_host_var.get().strip() or "127.0.0.1",
            "port": self.d_port_var.get().strip() or "5774",
            "token": self.d_token_var.get().strip(),
            "npsn": self.d_npsn_var.get().strip(),
            "semester": self.d_semester_var.get().strip(),
            "kkm": self.d_kkm_var.get().strip() or "70",
        }
        simpan_pengaturan(self.pengaturan)

    @staticmethod
    def _tulis_ke(kotak, teks):
        kotak.configure(state="normal")
        kotak.insert("end", teks + "\n")
        kotak.see("end")
        kotak.configure(state="disabled")

    def _tulis(self, teks):
        self._tulis_ke(self.catatan, teks)

    def _tulis_d(self, teks):
        self._tulis_ke(self.d_catatan, teks)

    # -- interaksi tab ARKAS --
    def _mulai(self):
        if self._sedang_jalan:
            return
        db = self.db_var.get().strip()
        sandi = self.sandi_var.get()
        url, token = self._profil_aktif()
        if not db or not os.path.isfile(db):
            self._tulis("!! Database ARKAS belum dipilih atau berkasnya "
                        "tidak ditemukan — sinkron dibatalkan.")
            return
        if not sandi:
            self._tulis("!! Kata sandi database masih kosong — "
                        "sinkron dibatalkan.")
            return
        if not token:
            self._tulis("!! Token sinkron tujuan terpilih masih "
                        "kosong — isi di tab Pengaturan, sinkron "
                        "dibatalkan.")
            return
        if tampak_seperti_hash(token):
            self._tulis("!! Token ini tampak seperti HASH dari "
                        "database (kolom token_hash) — itu bukan "
                        "tokennya. Yang harus diisi adalah TOKEN ASLI "
                        "yang ditampilkan perintah `php artisan "
                        "bos:token` di myschool tujuan (sekali tampil). "
                        "Server menyimpan hash-nya saja; mengisi hash "
                        "di sini pasti ditolak (401). Sinkron "
                        "dibatalkan.")
            return
        if not url:
            self._tulis("!! URL myschool tujuan terpilih masih "
                        "kosong — isi di tab Pengaturan, sinkron "
                        "dibatalkan.")
            return

        self._simpan_isian()
        cfg = {
            "db_path": db, "url": url, "token": token,
            "sandi": sandi, "penuh": bool(self.penuh_var.get()),
        }
        self._sedang_jalan = True
        self.tombol.configure(state="disabled")
        self.status_var.set("Sedang sinkron…")
        self._tulis(f"— Memulai sinkron ke {url} —")
        jalankan_sinkron(
            cfg,
            on_line=lambda baris: self.after(0, self._tulis, baris),
            on_selesai=lambda kode: self.after(0, self._selesai, kode),
        )

    def _selesai(self, kode):
        self._sedang_jalan = False
        self.tombol.configure(state="normal")
        if kode == 0:
            self.status_var.set("Sinkron selesai.")
        else:
            self.status_var.set(
                "Selesai dengan kegagalan — lihat catatan terakhir.")

    # -- interaksi tab Dapodik --
    def _cfg_dapodik(self, perintah):
        url, token_myschool = self._profil_aktif()
        return {
            "perintah": perintah,
            "host": self.d_host_var.get().strip(),
            "port": self.d_port_var.get().strip(),
            "token_dapodik": self.d_token_var.get().strip(),
            "npsn": self.d_npsn_var.get().strip(),
            "semester": self.d_semester_var.get().strip(),
            "kkm": self.d_kkm_var.get().strip(),
            "url": url,
            "token_myschool": token_myschool,
            "kering": bool(self.d_kering_var.get()),
            "rombel": self.d_rombel_var.get().strip(),
        }

    def _kirim_dapodik(self, cfg, perintah):
        self._simpan_isian()
        self._perintah_d_terakhir = perintah
        self._dapodik_jalan = True
        for b in self.tombol_dapodik:
            b.configure(state="disabled")
        self.tombol_terapkan.configure(state="disabled")
        self.d_status_var.set(f"Menjalankan {perintah}…")
        self._tulis_d(f"— Memulai {perintah} —")
        if perintah == "sinkron":
            self._path_rekap = None
        jalankan_dapodik(
            cfg,
            on_line=lambda baris: self.after(0, self._baris_d, baris),
            on_selesai=lambda kode: self.after(0, self._selesai_d, kode),
        )

    def _baris_d(self, baris):
        """Baris keluaran agen: tangkap penanda REKAP_JSON untuk
        panel penyelesaian, lalu tulis ke Log seperti biasa."""
        if baris.startswith("REKAP_JSON: "):
            self._path_rekap = baris[len("REKAP_JSON: "):].strip()
        self._tulis_d(baris)

    def _mulai_dapodik(self, perintah):
        if self._dapodik_jalan:
            return
        cfg = self._cfg_dapodik(perintah)
        if not cfg["token_dapodik"]:
            self._tulis_d("!! Token Dapodik masih kosong — dibatalkan. "
                          "Isi di tab Pengaturan (token ada di aplikasi "
                          "Dapodik, menu Pengaturan → WebService).")
            return
        if not cfg["npsn"]:
            self._tulis_d("!! NPSN masih kosong — isi di tab "
                          "Pengaturan, lalu ulangi.")
            return
        if perintah != "tes" and not cfg["semester"]:
            self._tulis_d("!! Semester Dapodik masih kosong "
                          "(mis. 20261) — isi di tab Pengaturan.")
            return
        if perintah in ("sinkron", "kirim-nilai", "pasangkan"):
            if not cfg["url"] or not cfg["token_myschool"]:
                self._tulis_d("!! URL / token MySchool untuk tujuan "
                              "terpilih belum diisi — atur di tab "
                              "Pengaturan.")
                return
            if tampak_seperti_hash(cfg["token_myschool"]):
                self._tulis_d("!! Token MySchool tampak seperti HASH "
                              "database, bukan token asli dari "
                              "`php artisan bos:token` — dibatalkan.")
                return
        self._kirim_dapodik(cfg, perintah)

    def _selesai_d(self, kode):
        self._dapodik_jalan = False
        for b in self.tombol_dapodik:
            b.configure(state="normal")
        self.tombol_terapkan.configure(state="normal")
        if kode == 0:
            self.d_status_var.set("Selesai.")
        else:
            self.d_status_var.set(
                "Selesai dengan kegagalan — lihat catatan terakhir.")
        # Sesudah Terapkan Pilihan berhasil, daftar di tab adalah
        # data SEBELUM penerapan — jangan tampilkan lagi. Jalankan
        # sinkron ulang otomatis (mode nyata, bukan pratinjau) agar
        # daftar tersegar dan turunannya (anggota, pengampu, wali)
        # ikut teradopsi.
        if (getattr(self, "_perintah_d_terakhir", "") == "pasangkan"
                and kode == 0):
            self._tulis_d("Pilihan diterapkan — daftar disegarkan "
                          "dengan sinkron ulang otomatis.")
            cfg = self._cfg_dapodik("sinkron")
            cfg["kering"] = False
            self._kirim_dapodik(cfg, "sinkron")
            return
        if self._path_rekap:
            hasil = muat_rekap(self._path_rekap)
            if hasil:
                self._isi_hasil(hasil)

    # -- panel penyelesaian (tab hasil) --
    def _isi_hasil(self, hasil):
        """Isi tab PTK/Rombel/Siswa/Pengampu/Lainnya dari balasan
        sinkron terakhir (rekap + rinci)."""
        rekap = hasil.get("rekap") or {}
        # Balasan tanpa kunci 'rinci' = MySchool tujuan masih versi
        # lama (belum ada panel penyelesaian) — tab harus mengakuinya,
        # bukan mengklaim semua beres.
        self._versi_lama = "rinci" not in hasil
        rinci = hasil.get("rinci") or {}
        self._pilihan = {}
        ringkas = {
            "ptk": f"PTK — diadopsi {rekap.get('ptk_diadopsi', 0)}, "
                   f"tak cocok {rekap.get('ptk_tak_cocok', 0)}",
            "siswa": f"Siswa — menunggu keputusan "
                     f"{rekap.get('siswa_menunggu', 0)}, "
                     f"diadopsi {rekap.get('siswa_diadopsi', 0)}, "
                     f"diperbarui {rekap.get('siswa_diperbarui', 0)}, "
                     f"tetap {rekap.get('siswa_tetap', 0)}",
            "pengampu": f"Pengampu — diadopsi "
                        f"{rekap.get('pengampu_diadopsi', 0)}, tetap "
                        f"{rekap.get('pengampu_tetap', 0)}, tak cocok "
                        f"{rekap.get('pengampu_tak_cocok', 0)}, "
                        f"dilewati {rekap.get('pengampu_dilewati', 0)}",
        }
        for jenis in ("ptk", "siswa", "pengampu"):
            self._isi_tab_entitas(jenis, rinci.get(jenis) or [],
                                  ringkas[jenis])
        # Rombel: tampilkan semua rombel + statusnya.
        bingkai = self.bingkai_entitas["rombel"]
        for anak in bingkai.winfo_children():
            anak.destroy()
        daftar_rombel = rinci.get("rombel") or []
        ctk.CTkLabel(
            bingkai,
            text=f"Rombel — menunggu keputusan "
                 f"{rekap.get('rombel_menunggu', 0)}, "
                 f"diadopsi {rekap.get('rombel_diadopsi', 0)}, "
                 f"total {len(daftar_rombel)}",
            font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=8, pady=(8, 4))
        self._pilihan["rombel"] = []
        if not daftar_rombel:
            teks_kosong = ("Rincian rombel belum tersedia: MySchool "
                           "tujuan masih versi lama. Perbarui MySchool "
                           "lalu sinkron ulang."
                           if self._versi_lama else
                           "Tidak ada rombel pada hasil sinkron terakhir.")
            ctk.CTkLabel(bingkai, text=teks_kosong, wraplength=640).pack(
                anchor="w", padx=8, pady=4)
        for entri in daftar_rombel:
            teks = f"• {entri.get('label', '?')} — {entri.get('status', '')}"
            ctk.CTkLabel(bingkai, text=teks).pack(anchor="w", padx=8, pady=1)
            if entri.get("info"):
                ctk.CTkLabel(bingkai, text="   " + entri["info"],
                             wraplength=640).pack(anchor="w", padx=8, pady=1)
            self._baris_pasangan(bingkai, "rombel", entri)
        # Hanya di MySchool: daftar sebaliknya (informasi saja).
        self._isi_tab_sebaliknya(hasil.get("sebaliknya"))
        # Lainnya: catatan rekap.
        self.lain_catatan.configure(state="normal")
        self.lain_catatan.delete("1.0", "end")
        for catatan in rekap.get("catatan") or []:
            self.lain_catatan.insert("end", f"• {catatan}\n")
        self.lain_catatan.insert(
            "end", f"\nReferensi mapel Dapodik diperbarui: "
                   f"{rekap.get('mapel_ref_diperbarui', 0)} baris.\n")
        self.lain_catatan.configure(state="disabled")

    def _isi_tab_entitas(self, jenis, daftar, judul):
        bingkai = self.bingkai_entitas[jenis]
        for anak in bingkai.winfo_children():
            anak.destroy()
        ctk.CTkLabel(bingkai, text=judul,
                     font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=8, pady=(8, 4))
        self._pilihan[jenis] = []
        if not daftar:
            if self._versi_lama:
                teks_kosong = ("Rincian belum tersedia: MySchool tujuan "
                               "masih versi lama (rekap menyebut ada "
                               "yang tak cocok, tetapi rincian + "
                               "kandidatnya belum dikirim). Perbarui "
                               "MySchool — git pull di branch "
                               "feat/erapor-fase1 atau paket hosting "
                               "terbaru — lalu sinkron ulang.")
            else:
                teks_kosong = ("Tidak ada yang menunggu keputusan "
                               "— semua beres.")
            ctk.CTkLabel(bingkai, text=teks_kosong, wraplength=640).pack(
                anchor="w", padx=8, pady=4)
            return
        for entri in daftar:
            ctk.CTkLabel(
                bingkai, text=f"• {entri.get('label', '?')}",
                font=ctk.CTkFont(weight="bold")).pack(
                anchor="w", padx=8, pady=(6, 0))
            if entri.get("info"):
                ctk.CTkLabel(bingkai, text=entri["info"],
                             wraplength=640).pack(anchor="w", padx=8, pady=1)
            self._baris_pasangan(bingkai, jenis, entri)

    def _isi_tab_sebaliknya(self, sebaliknya):
        """Tab 'Hanya di MySchool': record MySchool yang tidak ada
        di data Dapodik — daftar informasi saja, tanpa tindakan."""
        bingkai = self.bingkai_sebaliknya
        for anak in bingkai.winfo_children():
            anak.destroy()
        if sebaliknya is None:
            ctk.CTkLabel(
                bingkai,
                text="Daftar ini belum tersedia: MySchool tujuan "
                     "masih versi lama. Perbarui MySchool lalu "
                     "sinkron ulang.",
                wraplength=640).pack(anchor="w", padx=8, pady=8)
            return
        total = sum(len(sebaliknya.get(j) or [])
                    for j in ("ptk", "siswa", "rombel"))
        ctk.CTkLabel(
            bingkai,
            text=f"Hanya di MySchool — {total} record tidak ada "
                 f"di data Dapodik. Daftar informasi saja; sinkron "
                 f"tidak mengubah atau menghapusnya.",
            font=ctk.CTkFont(weight="bold"), wraplength=640).pack(
            anchor="w", padx=8, pady=(8, 4))
        if not total:
            ctk.CTkLabel(
                bingkai,
                text="Tidak ada — semua record MySchool ada "
                     "padanannya di Dapodik.").pack(
                anchor="w", padx=8, pady=4)
            return
        arti_status = {
            "hilang": "sudah terhubung, tapi tidak ada lagi di "
                      "data Dapodik",
            "belum": "belum terhubung ke Dapodik",
        }
        for jenis, judul in (("ptk", "PTK"), ("siswa", "Siswa"),
                             ("rombel", "Rombel")):
            daftar = sebaliknya.get(jenis) or []
            if not daftar:
                continue
            ctk.CTkLabel(
                bingkai, text=f"{judul} ({len(daftar)})",
                font=ctk.CTkFont(weight="bold")).pack(
                anchor="w", padx=8, pady=(10, 2))
            for entri in daftar:
                status = arti_status.get(entri.get("status"),
                                         entri.get("status", ""))
                ctk.CTkLabel(
                    bingkai,
                    text=f"• {entri.get('label', '?')} — {status}",
                ).pack(anchor="w", padx=8, pady=1)
                if entri.get("info"):
                    ctk.CTkLabel(
                        bingkai, text="   " + entri["info"],
                        wraplength=640).pack(anchor="w", padx=8, pady=1)

    def _baris_pasangan(self, bingkai, jenis, entri):
        """Satu baris keputusan: dropdown berisi 'Lewati', pilihan
        'Buat baru dari data Dapodik' (bila rincian membawa bahan
        pembuatannya dan jenisnya layak dibuat), dan kandidat
        pasangan MySchool."""
        kandidat = entri.get("kandidat") or []
        bisa_buat = bool(entri.get("data")) and (
            jenis in ("ptk", "rombel")
            or (jenis == "siswa" and entri.get("status") == "baru"))
        if not kandidat and not bisa_buat:
            return
        peta = {}
        nilai_menu = [LEWATI]
        if bisa_buat:
            nilai_menu.append(BUAT_BARU)
        for k in kandidat:
            label = str(k.get("label", "?"))
            # Label kembar dalam satu baris: bedakan dengan id-nya.
            if label in peta:
                label = f"{label} [#{k.get('id')}]"
            peta[label] = k.get("id")
            nilai_menu.append(label)
        var = ctk.StringVar(value=LEWATI)
        menu = ctk.CTkOptionMenu(bingkai, variable=var, values=nilai_menu,
                                 width=460)
        menu.pack(anchor="w", padx=8, pady=(1, 4))
        self._pilihan.setdefault(jenis, []).append(
            {"dapodik_id": entri.get("dapodik_id"), "var": var,
             "peta": peta,
             "data": entri.get("data") if bisa_buat else None})

    def _terapkan_pasangan(self):
        if self._dapodik_jalan:
            return
        daftar = []
        for jenis, baris_list in self._pilihan.items():
            for baris in baris_list:
                teks_pilihan = baris["var"].get()
                if teks_pilihan == BUAT_BARU and baris.get("data"):
                    daftar.append({"jenis": jenis,
                                   "dapodik_id": baris["dapodik_id"],
                                   "aksi": "baru",
                                   "data": baris["data"],
                                   "target_id": None})
                else:
                    daftar.append({"jenis": jenis,
                                   "dapodik_id": baris["dapodik_id"],
                                   "aksi": "pasang",
                                   "target_id": baris["peta"].get(
                                       teks_pilihan)})
        pasangan = pasangan_dari_pilihan(daftar)
        if not pasangan:
            self._tulis_d("Tidak ada yang dipilih untuk diterapkan "
                          "— semua masih 'Lewati'. Pilih dulu di tab "
                          "PTK / Siswa / Rombel / Pengampu.")
            self.tab_hasil.set("Log")
            return
        path = _path_data("pasangan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"pasangan": pasangan}, f, ensure_ascii=False, indent=1)
        cfg = self._cfg_dapodik("pasangkan")
        cfg["pasangan_json"] = path
        # Validasi token MySchool sama seperti sinkron.
        if not cfg["url"] or not cfg["token_myschool"]:
            self._tulis_d("!! URL / token MySchool untuk tujuan "
                          "terpilih belum diisi — atur di tab "
                          "Pengaturan.")
            return
        self.tab_hasil.set("Log")
        self._kirim_dapodik(cfg, "pasangkan")


def main():
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")
    AplikasiSinkron().mainloop()


if __name__ == "__main__":
    main()
