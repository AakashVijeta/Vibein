"""
Build the Python backend into a single-folder exe using PyInstaller.
Run: python build_python.py
Output: dist/vibn-backend/vibn-backend.exe
"""
import PyInstaller.__main__
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
PYTHON_DIR = os.path.join(ROOT, "python")

PyInstaller.__main__.run([
    os.path.join(PYTHON_DIR, "main.py"),
    "--name", "vibn-backend",
    "--distpath", os.path.join(ROOT, "dist", "python"),
    "--workpath", os.path.join(ROOT, "build", "pyinstaller"),
    "--specpath", os.path.join(ROOT, "build"),
    # One-folder mode (faster startup than one-file)
    "--noconfirm",
    "--console",           # needs stdin/stdout for IPC
    # Hidden imports that PyInstaller misses
    "--hidden-import", "pycaw",
    "--hidden-import", "pycaw.pycaw",
    "--hidden-import", "comtypes",
    "--hidden-import", "comtypes.stream",
    "--hidden-import", "yt_dlp",
    "--hidden-import", "vlc",
    "--hidden-import", "psutil",
    # Collect all yt_dlp extractors (large but necessary)
    "--collect-all", "yt_dlp",
    # Add all our Python source files as data
    "--add-data", f"{os.path.join(PYTHON_DIR, 'game_database.py')};.",
    "--add-data", f"{os.path.join(PYTHON_DIR, 'game_detector.py')};.",
    "--add-data", f"{os.path.join(PYTHON_DIR, 'vibe_engine.py')};.",
    "--add-data", f"{os.path.join(PYTHON_DIR, 'audio_monitor.py')};.",
    "--add-data", f"{os.path.join(PYTHON_DIR, 'playback_engine.py')};.",
    "--add-data", f"{os.path.join(PYTHON_DIR, 'recommender.py')};.",
    # Bundle the .env file so the API key is available
    "--add-data", f"{os.path.join(PYTHON_DIR, '.env')};.",
])
