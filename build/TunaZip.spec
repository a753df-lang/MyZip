# PyInstaller 설정. build.bat이 사용합니다.
# 시작 속도를 위해 onedir(폴더형)으로 만듭니다.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "TunaZip.py")],
    pathex=[ROOT],
    datas=[
        (os.path.join(ROOT, "assets"), "assets"),
        (os.path.join(ROOT, "build", "engine"), "engine"),     # 7z.exe, 7z.dll, License.txt
    ],
    hiddenimports=["send2trash"],
    excludes=["tkinter", "unittest", "pytest", "PyQt6.QtWebEngineCore", "PyQt6.QtQml", "PyQt6.QtQuick",
              "PyQt6.QtMultimedia", "PyQt6.QtPdf", "PyQt6.QtSql", "PyQt6.QtBluetooth"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="TunaZip",
    icon=os.path.join(ROOT, "assets", "tunazip.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="TunaZip", upx=False)
