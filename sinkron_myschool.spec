# -*- mode: python ; coding: utf-8 -*-
"""Spesifikasi PyInstaller untuk aplikasi Sinkron MySchool.

Menghasilkan SATU folder dist/SinkronMySchool berisi dua exe:
- SinkronMySchool.exe : jendela UI (tanpa konsol)
- sinkron-agen.exe    : exe konsol pendamping yang menjalankan
                        agen ARKAS / Dapodik atas perintah UI

Bangun dengan:  py -3.11 -m PyInstaller --clean --noconfirm sinkron_myschool.spec
(atau jalankan bangun_installer.bat yang sekalian membuat installer)
"""
from PyInstaller.utils.hooks import collect_data_files

datas_ctk = collect_data_files("customtkinter")

a_ui = Analysis(
    ["sinkron_ui.py"],
    pathex=[],
    binaries=[],
    datas=datas_ctk,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

a_agen = Analysis(
    ["agen_main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["sinkron", "sinkron_dapodik", "sqlcipher3"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz_ui = PYZ(a_ui.pure)
pyz_agen = PYZ(a_agen.pure)

exe_ui = EXE(
    pyz_ui,
    a_ui.scripts,
    [],
    exclude_binaries=True,
    name="SinkronMySchool",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

exe_agen = EXE(
    pyz_agen,
    a_agen.scripts,
    [],
    exclude_binaries=True,
    name="sinkron-agen",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)

coll = COLLECT(
    exe_ui,
    a_ui.binaries,
    a_ui.datas,
    exe_agen,
    a_agen.binaries,
    a_agen.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="SinkronMySchool",
)
