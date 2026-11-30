"""Titik masuk exe pendamping agen (sinkron-agen.exe).

Pada bentuk terpasang tidak ada berkas .py yang bisa dijalankan
langsung, jadi UI memanggil exe konsol ini:

    sinkron-agen.exe arkas   --db ... --url ...   (agen ARKAS)
    sinkron-agen.exe dapodik <perintah> ...       (agen Dapodik)

Konfigurasi & rahasia diteruskan UI lewat variabel lingkungan,
persis seperti mode skrip. Berkas ini hanya meneruskan argumen ke
fungsi main() agen yang sesuai; logika agen tidak berubah.
"""

import sys


def main():
    args = sys.argv[1:]
    if not args:
        print("Pemakaian: sinkron-agen.exe arkas|dapodik "
              "[argumen agen...]")
        return 2
    mode, sisa = args[0], args[1:]
    if mode == "arkas":
        import sinkron
        sys.argv = ["sinkron.py"] + sisa
        return sinkron.main()
    if mode == "dapodik":
        import sinkron_dapodik
        sys.argv = ["sinkron_dapodik.py"] + sisa
        # main() agen Dapodik memanggil sys.exit sendiri bila gagal.
        sinkron_dapodik.main()
        return 0
    print(f"Mode tidak dikenal: {mode} (harus 'arkas' atau 'dapodik')")
    return 2


if __name__ == "__main__":
    sys.exit(main())
