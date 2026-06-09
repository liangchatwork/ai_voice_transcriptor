# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules, collect_data_files


hiddenimports = []

# Core GUI
hiddenimports += collect_submodules("customtkinter")

# Whisper / PyTorch stack
hiddenimports += collect_submodules("whisper")
hiddenimports += collect_submodules("torch")
hiddenimports += collect_submodules("torchaudio")

# App modules
hiddenimports += collect_submodules("app")


datas = []

# App source / assets
datas += [
    ("app", "app"),
    ("assets", "assets"),
]

# Important:
# openai-whisper needs runtime asset files such as:
# whisper/assets/mel_filters.npz
datas += collect_data_files("whisper")

# CustomTkinter also needs internal theme/assets files
datas += collect_data_files("customtkinter")


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest",
        "tests",
        "transformers",
        "accelerate",
        "safetensors",
        "huggingface_hub",
        "tensorflow",
        "jax",
        "flax",
        "matplotlib",
        "notebook",
        "IPython",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AIVoiceTranscriptor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="AIVoiceTranscriptor",
)