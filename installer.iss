; FL Studio AI Tutor installer
#define MyAppName "FL Studio AI Tutor"
#define MyAppVersion "1.0.0"

[Setup]
AppId={{D4E5F6A7-B8C9-0123-DEF0-456789012345}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=C:/FusionGate/installers
OutputBaseFilename=FLStudioTutor_Setup_{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets/icon.ico
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "install.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "data/textbook.json"; DestDir: "{app}/data"; Flags: ignoreversion skipifsourcedoesntexist
Source: "assets/background.jpg"; DestDir: "{app}/assets"; Flags: ignoreversion skipifsourcedoesntexist
Source: "assets/icon.ico"; DestDir: "{app}/assets"; Flags: ignoreversion skipifsourcedoesntexist
Source: "assets/icon.png"; DestDir: "{app}/assets"; Flags: ignoreversion skipifsourcedoesntexist

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\install.ps1"" -NoLaunch"; WorkingDir: "{app}"; StatusMsg: "Установка (venv + pip + Ollama)..."; Flags: runhidden waituntilterminated

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\logs"
