"""Rebuild all v8 analyses, figures, offline site data and Word documents."""
from pathlib import Path
import os
import subprocess
import sys

root=Path(__file__).resolve().parent
env=os.environ.copy()
env['OPENBLAS_NUM_THREADS']='1'
env['MPLBACKEND']='Agg'
for script in ('analysis/run.py','paper/build_manuscript.py','paper/build_supplement.py','analysis/verify.py'):
    subprocess.run([sys.executable,str(root/script)],cwd=root,env=env,check=True)

