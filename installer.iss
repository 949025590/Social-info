[Setup]
AppId={{8A3F57B8-16E6-4C1D-9A1B-949025590001}
AppName=Social Info
AppVersion=0.4.0
AppPublisher=Social Info
AppPublisherURL=https://github.com/949025590/Social-info
VersionInfoVersion=0.4.0.0
VersionInfoProductVersion=0.4.0.0
VersionInfoDescription=Social Info Installer
VersionInfoCompany=Social Info
VersionInfoProductName=Social Info
UninstallDisplayName=Social Info
DefaultDirName={localappdata}\Programs\SocialInfo
DefaultGroupName=Social Info
UsePreviousAppDir=yes
UsePreviousTasks=yes
PrivilegesRequired=lowest
OutputDir=dist\installer
OutputBaseFilename=SocialInfo-Setup-0.4.0
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\SocialInfo.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务"
Name: "startupicon"; Description: "开机自动启动"; GroupDescription: "附加任务"; Flags: unchecked

[Files]
Source: "dist\SocialInfo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Social Info"; Filename: "{app}\SocialInfo.exe"
Name: "{autodesktop}\Social Info"; Filename: "{app}\SocialInfo.exe"; Tasks: desktopicon
Name: "{userstartup}\Social Info"; Filename: "{app}\SocialInfo.exe"; Tasks: startupicon

[Run]
Filename: "{app}\SocialInfo.exe"; Description: "立即启动 Social Info"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\SocialInfo.exe"; Parameters: "--shutdown"; Flags: runhidden

[Code]
function IsAppRunning: Boolean;
var
  ResultCode: Integer;
  Output: AnsiString;
  TempFile: String;
begin
  TempFile := ExpandConstant('{tmp}\social-info-processes.txt');
  Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq SocialInfo.exe" /FO CSV /NH > "' + TempFile + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := False;
  if LoadStringFromFile(TempFile, Output) then
    Result := Pos('socialinfo.exe', Lowercase(Output)) > 0;
  DeleteFile(TempFile);
end;

procedure WaitForAppExit(TimeoutMs: Integer);
var
  Elapsed: Integer;
begin
  Elapsed := 0;
  while IsAppRunning and (Elapsed < TimeoutMs) do
  begin
    Sleep(500);
    Elapsed := Elapsed + 500;
  end;
end;

function InitializeSetup: Boolean;
var
  ResultCode: Integer;
  OldAppDir: String;
begin
  Result := True;
  if IsAppRunning then
  begin
    if (not WizardSilent) and (MsgBox('检测到 Social Info 正在运行。'#13#10#13#10 +
      '选择“是”关闭当前程序并继续更新；选择“否”退出安装。登录配置会保留。',
      mbConfirmation, MB_YESNO) = IDNO) then
    begin
      Result := False;
      Exit;
    end;
    OldAppDir := '';
    RegQueryStringValue(HKEY_CURRENT_USER,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\8A3F57B8-16E6-4C1D-9A1B-949025590001_is1',
      'InstallLocation', OldAppDir);
    if (OldAppDir <> '') and FileExists(OldAppDir + '\SocialInfo.exe') then
      Exec(OldAppDir + '\SocialInfo.exe', '--shutdown', '', SW_HIDE,
        ewWaitUntilTerminated, ResultCode);
    WaitForAppExit(10000);
    if IsAppRunning then
      Exec('taskkill.exe', '/IM SocialInfo.exe /F', '', SW_HIDE,
        ewWaitUntilTerminated, ResultCode);
  end;
end;
