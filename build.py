"""Rebuilds everything: python build.py (add --offline to reuse the last download)."""
import subprocess, sys
here = __file__.rpartition("/")[0] or "."
for step in ["fetch.py", "spx.py", "build_data.py", "build_page.py"][2 if "--offline" in sys.argv else 0:]:
    subprocess.run([sys.executable, f"src/{step}"], check=step != "spx.py", cwd=here)      # the options download is optional: the build goes on without it
