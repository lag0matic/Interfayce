#define AppName "Interfayce"
#ifndef AppVersion
#define AppVersion "1.2.54"
#endif
#define AppPublisher "Lag0Matic"

[Setup]
AppId={{C781A96B-79E7-4F86-B5BE-56D5970C53A8}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\Interfayce
DefaultGroupName=Interfayce
DisableProgramGroupPage=yes
OutputDir=out\installer
OutputBaseFilename=Interfayce-Setup-{#AppVersion}
SetupIconFile=..\assets\branding\interfayce.ico
UninstallDisplayIcon={app}\InterfayceOverlay.exe
Compression=lzma2/ultra64
SolidCompression=yes
ArchiveExtraction=full
WizardStyle=modern dynamic
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: ".cache\parakeet-model.zip"; DestDir: "{tmp}"; DestName: "interfayce-parakeet.zip"; Flags: nocompression deleteafterinstall
Source: "{tmp}\interfayce-parakeet.zip"; DestDir: "{app}\models\parakeet"; ExternalSize: {#ModelUnpackedSize}; Flags: external extractarchive ignoreversion recursesubdirs createallsubdirs
Source: "out\stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Interfayce"; Filename: "{app}\InterfayceOverlay.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Interfayce"; Filename: "{app}\InterfayceOverlay.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\InterfayceOverlay.exe"; Description: "Launch Interfayce"; Flags: nowait postinstall skipifsilent unchecked

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "InterfayceWindowRecovery"; Flags: deletevalue

[InstallDelete]
Type: files; Name: "{group}\Recover VR windows.lnk"
Type: files; Name: "{app}\InterfayceWindowRecovery.exe"

[UninstallRun]
Filename: "{app}\InterfayceOverlay.exe"; Parameters: "--shutdown"; RunOnceId: "StopInterfayce"; Flags: runhidden waituntilterminated skipifdoesntexist

[Code]
function OpenEvent(DesiredAccess: Cardinal; InheritHandle: Boolean; Name: string): THandle;
  external 'OpenEventW@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function HasParkedWindows: Boolean;
var
  RecordFile: TFindRec;
begin
  Result := FindFirst(ExpandConstant('{localappdata}\Interfayce\private-windows\*.bin'), RecordFile);
  if Result then FindClose(RecordFile);
end;

function PrepareToInstall(var NeedsRestart: Boolean): string;
var
  Helper: string;
  OverlayEvent: THandle;
  ExitCode: Integer;
begin
  Result := '';
  Helper := ExpandConstant('{app}\InterfayceWindowRecovery.exe');
  if FileExists(Helper) then begin
    { An old running overlay could park another window after the journal check. }
    OverlayEvent := OpenEvent($00100000, False, 'Local\InterfayceOverlayShutdown');
    if OverlayEvent <> 0 then begin
      CloseHandle(OverlayEvent);
      Result := 'Exit Interfayce from the system tray, then retry the upgrade.';
      Exit;
    end;
  end;
  if not HasParkedWindows then Exit;
  Result := 'Windows from the previous Interfayce installation still need recovery. Connect a physical monitor and run Recover VR windows from the previous installation, then retry.';
  if FileExists(Helper) then
    if Exec(Helper, '--quiet', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ExitCode) then
      if (ExitCode = 0) and not HasParkedWindows then Result := '';
end;
