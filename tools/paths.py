"""The repo's fixed paths: the original dump and the built image."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/Hayarigami 2 Portable.iso"
BUILD = ROOT / "build/hayarigami2_portable_en.iso"
