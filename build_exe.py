"""Construit AutoLogik.exe (à lancer sous Windows après `npm run build` dans frontend/)."""
import subprocess
import sys

sep = ";" if sys.platform == "win32" else ":"
subprocess.check_call([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--noconsole",
    "--name", "AutoLogik", "--icon", "packaging/AutoLogik.ico", "--add-data", f"frontend/dist{sep}frontend/dist",
    "--collect-submodules", "uvicorn", "--collect-submodules", "backend", "--hidden-import", "multipart", "--hidden-import", "pypdf",
    "desktop.py",
])
