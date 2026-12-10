[Setup]
AppName=Wynonaha Flasher
AppVersion=1.0
DefaultDirName={autopf}\Wynonaha Flasher
DefaultGroupName=Wynonaha Flasher
OutputDir=installer
OutputBaseFilename=WynonahaFlasher-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"

[Files]
Source: "dist\WynonahaFlasher.exe"; DestDir: "{app}"

[Icons]
Name: "{group}\Wynonaha Flasher"; Filename: "{app}\WynonahaFlasher.exe"
Name: "{autodesktop}\Wynonaha Flasher"; Filename: "{app}\WynonahaFlasher.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\WynonahaFlasher.exe"; Description: "Запустить Wynonaha Flasher"; Flags: nowait postinstall skipifsilent
