@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/5] 필요한 패키지 설치
python -m pip install -q -r requirements.txt pyinstaller pytest pytest-qt || goto :err

echo [2/5] 7-Zip 엔진 복사 (C:\Program Files\7-Zip 필요)
set SEVENZIP=C:\Program Files\7-Zip
if not exist "%SEVENZIP%\7z.exe" (
  echo 7-Zip이 설치되어 있지 않습니다. https://www.7-zip.org 에서 64비트 버전을 설치한 뒤 다시 실행하세요.
  goto :err
)
if not exist build\engine mkdir build\engine
copy /y "%SEVENZIP%\7z.exe" build\engine\ >nul || goto :err
copy /y "%SEVENZIP%\7z.dll" build\engine\ >nul || goto :err
copy /y "%SEVENZIP%\License.txt" build\engine\7-Zip-License.txt >nul

echo [3/5] 전체 기능 테스트 (하나라도 실패하면 빌드하지 않습니다)
set TUNAZIP_7Z=%CD%\build\engine\7z.exe
set QT_QPA_PLATFORM=offscreen
python -m pytest -q tests/test_core.py tests/test_updater.py || goto :err
python -m pytest -q tests/test_gui.py || goto :err
set QT_QPA_PLATFORM=

echo [4/5] 실행 파일 만들기
python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\work build\TunaZip.spec || goto :err

echo [5/5] 설치 파일 만들기 (Inno Setup 6 필요)
for /f %%v in ('python -c "from tunazip.version import VERSION;print(VERSION)"') do set VER=%%v
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
%ISCC% /Qp /DAppVersion=%VER% build\installer.iss || goto :err

python -c "import hashlib,sys;p=sys.argv[1];print('SHA256:',hashlib.sha256(open(p,'rb').read()).hexdigest())" dist\TunaZip-%VER%-Setup.exe
echo.
echo 완료: dist\TunaZip-%VER%-Setup.exe
echo GitHub 릴리스 설명에 위 SHA256 줄을 붙여 넣으면 자동 업데이트가 파일을 검증합니다.
exit /b 0

:err
echo.
echo 빌드를 중단했습니다.
exit /b 1
