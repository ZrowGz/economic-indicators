"""Rebuilds everything: python build.py (add --offline to reuse the last download)."""
import subprocess, sys
for step in ["fetch.py", "build_data.py", "build_page.py"][1 if "--offline" in sys.argv else 0:]:
    subprocess.run([sys.executable, f"src/{step}"], check=True, cwd=__file__.rpartition("/")[0] or ".")
