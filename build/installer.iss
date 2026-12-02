; Inno Setup 설치 파일 스크립트. build.bat이 /DAppVersion=x.y.z 를 넘겨줍니다.
; 관리자 권한 없이 설치되므로(사용자 계정에 설치) 자동 업데이트도 UAC 창 없이 진행됩니다.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "TunaZip"
#define AppExe "TunaZip.exe"

[Setup]
AppId={{6C1E2B7A-4F0D-4E7B-9A55-2D1F3C8B7E10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=정현원
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename={#AppName}-{#AppVersion}-Setup
SetupIconFile=..\assets\tunazip.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes

[Languages]
#if FileExists(CompilerPath + "Languages\Korean.isl")
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
#else
Name: "english"; MessagesFile: "compiler:Default.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "바탕화면에 아이콘 만들기"; Flags: unchecked
Name: "assoc"; Description: "압축파일을 더블클릭하면 TunaZip으로 열기"; Flags: unchecked

[Files]
Source: "..\dist\TunaZip\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; ───── 압축파일 우클릭: TunaZip ▸ 여기에 풀기 / "이름" 폴더에 풀기 / 열어보기 ─────
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.zip\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.7z\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rar\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tar\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.gz\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.tgz\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bz2\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xz\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.iso\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.cab\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\1smart"; ValueType: string; ValueName: "MUIVerb"; ValueData: "여기에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\1smart\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-smart ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\2folder"; ValueType: string; ValueName: "MUIVerb"; ValueData: "압축파일 이름 폴더에 풀기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\2folder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --x-folder ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\3open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "열어보기"
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.001\shell\TunaZip\shell\3open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""

; ───── 폴더 우클릭: TunaZip ▸ 안의 압축파일 모두 풀기 / ZIP으로 압축 / 메일로 보내기 ─────
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\1batch"; ValueType: string; ValueName: "MUIVerb"; ValueData: "안의 압축파일 모두 풀기"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\1batch\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --batch ""%1"""
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\2zip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "ZIP으로 압축"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\2zip\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --zip ""%1"""
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\3mail"; ValueType: string; ValueName: "MUIVerb"; ValueData: "메일로 보내기 (분할 압축)"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\3mail\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --mail ""%1"""
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\4fixnames"; ValueType: string; ValueName: "MUIVerb"; ValueData: "맥 한글 파일명 고치기"
Root: HKA; Subkey: "Software\Classes\Directory\shell\TunaZip\shell\4fixnames\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --fix-names ""%1"""

; ───── 일반 파일 우클릭: TunaZip ▸ ZIP으로 압축 / 메일로 보내기 ─────
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "TunaZip 압축"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe}"
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip"; ValueType: string; ValueName: "SubCommands"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip\shell\1zip"; ValueType: string; ValueName: "MUIVerb"; ValueData: "ZIP으로 압축"
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip\shell\1zip\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --zip ""%1"""
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip\shell\2mail"; ValueType: string; ValueName: "MUIVerb"; ValueData: "메일로 보내기 (분할 압축)"
Root: HKA; Subkey: "Software\Classes\*\shell\TunaZip\shell\2mail\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --mail ""%1"""

; ───── 더블클릭 연결(선택) ─────
Root: HKA; Subkey: "Software\Classes\TunaZip.Archive"; ValueType: string; ValueName: ""; ValueData: "압축파일"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\TunaZip.Archive\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\TunaZip.Archive\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.zip\OpenWithProgids"; ValueType: string; ValueName: "TunaZip.Archive"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.7z\OpenWithProgids"; ValueType: string; ValueName: "TunaZip.Archive"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.rar\OpenWithProgids"; ValueType: string; ValueName: "TunaZip.Archive"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc

[Run]
; 설치·업데이트가 끝나면 다시 실행 (자동 업데이트의 /SILENT 설치에서도 실행됨)
Filename: "{app}\{#AppExe}"; Description: "TunaZip 실행"; Flags: nowait postinstall
