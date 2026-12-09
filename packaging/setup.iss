#ifndef AppVersion
  #define AppVersion "0.5.1"
#endif
[Setup]
AppId={{571B099C-4386-438E-9BCA-BF71B0361B48}
AppName=NCSC RO1 Document Routing and Tracking - Experiment
AppVersion={#AppVersion}
AppPublisher=NCSC RO1 Project
AppPublisherURL=https://github.com/MeAngela-spec/NCSC-RO1_Project
DefaultDirName={localappdata}\Programs\NCSCRO1-Experiment
DefaultGroupName=NCSC RO1 Experiment
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
AppMutex=Local\NCSCRO1Experiment
SetupIconFile=..\assets\ncsc.ico
UninstallDisplayIcon={app}\NCSCRO1.exe
OutputDir=..\installer-output
OutputBaseFilename=NCSC-RO1-Experiment-Setup-{#AppVersion}
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=no
InfoBeforeFile=installer-info.txt

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start when I sign in to Windows (useful on the host PC)"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\NCSCRO1\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\NCSC RO1 Experiment"; Filename: "{app}\NCSCRO1.exe"; AppUserModelID: "NCSC.RO1.DocumentTracking.Experiment"
Name: "{group}\Connection settings"; Filename: "{app}\NCSCRO1.exe"; Parameters: "--configure"
Name: "{group}\Desktop guide"; Filename: "{sys}\notepad.exe"; Parameters: """{app}\_internal\DESKTOP-GUIDE.md"""
Name: "{autodesktop}\NCSC RO1 Experiment"; Filename: "{app}\NCSCRO1.exe"; Tasks: desktopicon
Name: "{userstartup}\NCSC RO1 Experiment"; Filename: "{app}\NCSCRO1.exe"; Tasks: startup

[Run]
Filename: "{app}\NCSCRO1.exe"; Description: "Open NCSC RO1"; Flags: nowait postinstall skipifsilent runasoriginaluser

; Never uninstall or overwrite the separate user's workspace data directory.
