#ifndef AppVersion
  #error AppVersion must be passed to the compiler
#endif

[Setup]
AppId=SaveYourStorage
AppName=SaveYourStorage
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}.0
AppPublisher=Giuseppe Antonino Cotroneo
DefaultDirName={localappdata}\Programs\SaveYourStorage
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
UninstallDisplayIcon={app}\SaveYourStorage.exe
OutputDir=..\dist
OutputBaseFilename=SaveYourStorage-Setup
SetupIconFile=..\assets\icon.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\SaveYourStorage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SaveYourStorage"; Filename: "{app}\SaveYourStorage.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\SaveYourStorage.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,SaveYourStorage}"; Flags: nowait postinstall skipifsilent
