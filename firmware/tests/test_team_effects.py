from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 exe=Path(d)/'team'
 subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(r/'src'),str(r/'tests/test_team_effects.cpp'),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
