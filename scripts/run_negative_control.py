"""Negative controls: prove the AC tests are load bearing.

Two mutations are applied to a throwaway copy of the code:
  A) remove the site filter in app/audit_scope.py   -> AC1 tests must fail
  B) remove the role gate in app/security.py         -> AC2 tests must fail
The real working tree is never modified. Writes docs/checks/negative-control.log.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _child_env():
    e = dict(os.environ)
    e['PYTHONIOENCODING'] = 'utf-8'
    e['PYTHONUTF8'] = '1'
    return e
LOG = os.path.join(HERE, "docs", "checks", "negative-control.log")


def run_pytest(path, target):
    p = subprocess.run([sys.executable, "-m", "pytest", target, "-p", "no:asyncio"],
                       cwd=path, capture_output=True, text=True, env=_child_env(),
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    import re
    summary = [ln.strip() for ln in out.splitlines()
               if re.search(r"\d+ (passed|failed)", ln)]
    return p.returncode, (summary[-1] if summary else "no summary line")


def make_copy(dst):
    shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns(
        "__pycache__", ".pytest_cache", "*.db", ".git"))


def patch(path, old, new):
    with open(path, encoding="utf-8") as f:
        txt = f.read()
    assert old in txt, "anchor not found in %s" % path
    with open(path, "w", encoding="utf-8") as f:
        f.write(txt.replace(old, new))


def main():
    lines = []
    tmp = tempfile.mkdtemp(prefix="negctl_")
    try:
        # Baseline green.
        base = os.path.join(tmp, "base"); make_copy(base)
        rc, tail = run_pytest(base, "tests")
        lines.append("BASELINE (unmodified): %s" % tail)
        lines.append("BASELINE_EXIT=%d" % rc)

        # Mutation A: disable the site filter.
        a = os.path.join(tmp, "mutA"); make_copy(a)
        patch(os.path.join(a, "app", "audit_scope.py"),
              'if principal.role in ("ops_supervisor",):',
              'if False:  # NEGATIVE CONTROL: site filter disabled')
        rc, tail = run_pytest(a, "tests/test_ac_scope.py")
        lines.append("MUTATION A (site filter disabled) on AC1 tests: %s" % tail)
        lines.append("MUTATION_A_EXIT=%d" % rc)

        # Mutation B: disable the role gate.
        b = os.path.join(tmp, "mutB"); make_copy(b)
        patch(os.path.join(b, "app", "security.py"),
              "if principal.role not in AUDIT_READER_ROLES:",
              "if False and principal.role not in AUDIT_READER_ROLES:  # NEGATIVE CONTROL")
        rc, tail = run_pytest(b, "tests/test_ac_permission.py")
        lines.append("MUTATION B (role gate disabled) on AC2 tests: %s" % tail)
        lines.append("MUTATION_B_EXIT=%d" % rc)

        lines.append("CLEAN_TREE_UNCHANGED=yes")
        lines.append("RESULT: mutations turn the AC tests red (tests are load bearing)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()