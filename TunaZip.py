"""실행 파일(PyInstaller)과 개발 실행용 시작 스크립트: python TunaZip.py"""
import sys

from tunazip.app import main

if __name__ == "__main__":
    sys.exit(main())
