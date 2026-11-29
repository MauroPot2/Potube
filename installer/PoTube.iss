[Setup]
AppId=PoTubeDesktop
AppName=PoTube
AppVersion=1.3.0rc1
DefaultDirName={localappdata}\Programs\PoTube
DefaultGroupName=PoTube
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=output
OutputBaseFilename=PoTube-1.3.0rc1-Setup
SetupIconFile=..\build\icons\potube.ico
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\PoTube.exe
[Files]
Source: "..\dist\PoTube\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\PoTube"; Filename: "{app}\PoTube.exe"
Name: "{userdesktop}\PoTube"; Filename: "{app}\PoTube.exe"; Tasks: desktopicon
[Tasks]
Name: "desktopicon"; Description: "Crea un collegamento sul desktop"; Flags: unchecked
[Run]
Filename: "{app}\PoTube.exe"; Description: "Avvia PoTube"; Flags: nowait postinstall skipifsilent
