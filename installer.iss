; Skrip Inno Setup 6 untuk installer Sinkron MySchool.
; Pemasangan PER-PENGGUNA (tanpa hak admin) ke
; %LOCALAPPDATA%\Programs\SinkronMySchool.
; Pengaturan pengguna tersimpan terpisah di
; %APPDATA%\SinkronMySchool sehingga selamat saat aplikasi
; dicopot atau dipasang ulang.
; Kompilasi: ISCC.exe installer.iss  (atau bangun_installer.bat)
; Hasil: Output\SinkronMySchool-Setup.exe

[Setup]
AppName=Sinkron MySchool
AppVersion=1.0
AppPublisher=MySchool
DefaultDirName={localappdata}\Programs\SinkronMySchool
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=SinkronMySchool-Setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayName=Sinkron MySchool
WizardStyle=modern

[Tasks]
Name: "ikonDesktop"; Description: "Buat ikon di desktop"; GroupDescription: "Ikon tambahan:"

[Files]
Source: "dist\SinkronMySchool\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{userprograms}\Sinkron MySchool"; Filename: "{app}\SinkronMySchool.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Sinkron MySchool"; Filename: "{app}\SinkronMySchool.exe"; WorkingDir: "{app}"; Tasks: ikonDesktop

[Run]
Filename: "{app}\SinkronMySchool.exe"; Description: "Jalankan Sinkron MySchool sekarang"; Flags: nowait postinstall skipifsilent
