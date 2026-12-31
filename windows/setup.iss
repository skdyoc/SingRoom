[Setup]
AppId=SingRoom
AppName=SingRoom
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\SingRoom
DefaultGroupName=SingRoom
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist
OutputBaseFilename=SingRoom-Setup-{#Version}-x64
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\SingRoom.exe
WizardStyle=modern
[Files]
Source: "..\.build\desktop\*"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\SingRoom"; Filename: "{app}\SingRoom.exe"
Name: "{autodesktop}\SingRoom"; Filename: "{app}\SingRoom.exe"
[Run]
Filename: "{app}\SingRoom.exe"; Description: "Open SingRoom"; Flags: nowait postinstall skipifsilent
