"""Run pytest and write docs/checks/pytest.log as UTF-8."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _child_env():
    e = dict(os.environ)
    e['PYTHONIOENCODING'] = 'utf-8'
    e['PYTHONUTF8'] = '1'
    return e
LOG = os.path.join(HERE, "docs", "checks", "pytest.log")

p = subprocess.run([sys.executable, "-m", "pytest", "-v", "-p", "no:asyncio"],
                   cwd=HERE, capture_output=True, text=True, env=_child_env(),
                   encoding="utf-8", errors="replace")
out = (p.stdout or "") + (p.stderr or "")
os.makedirs(os.path.dirname(LOG), exist_ok=True)
with open(LOG, "w", encoding="utf-8") as f:
    f.write(out.strip() + "\n")
    f.write("EXIT=%d\n" % p.returncode)
print(out)
print("EXIT=%d" % p.returncode)
sys.exit(p.returncode)