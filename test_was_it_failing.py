"""The check, tested on small projects where the right answer is known."""
import os, pathlib, subprocess, sys, pytest
TOOL = pathlib.Path(__file__).with_name('was_it_failing.py')


def sh(d, *a): return subprocess.run(a, cwd=d, check=True, capture_output=True, text=True, env={**os.environ, 'GIT_AUTHOR_NAME': 'a', 'GIT_AUTHOR_EMAIL': 'a@example.com', 'GIT_COMMITTER_NAME': 'a', 'GIT_COMMITTER_EMAIL': 'a@example.com'})


@pytest.fixture
def project(tmp_path):
    d = tmp_path / 'p'; d.mkdir(); (d / 'calc.py').write_text('def add(a, b): return a + b\ndef div(a, b): return a // b\n')
    (d / 'test_calc.py').write_text('from calc import add, div\ndef test_add(): assert add(1, 2) == 3\ndef test_div(): assert div(1, 2) == 0.5\n')
    sh(d, 'git', 'init', '-q'); sh(d, 'git', 'add', '-A'); sh(d, 'git', 'commit', '-qm', 'start'); return d


def ask(d, test, *opt, env=None):
    p = subprocess.run([sys.executable, str(TOOL), *opt, '--', sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', test], cwd=d, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def test_true_excuse(project):
    (project / 'calc.py').write_text('def add(a, b): return b + a\ndef div(a, b): return a // b\n')
    assert ask(project, 'test_calc.py::test_div')[0] == 0


def test_false_excuse(project):
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n')
    c, o = ask(project, 'test_calc.py::test_add'); assert c == 1 and 'the change broke it' in o


def test_committed_change_needs_base(project):
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n'); sh(project, 'git', 'commit', '-qam', 'break')
    assert ask(project, 'test_calc.py::test_add', '--base', 'HEAD~1')[0] == 1


def test_same_test_other_error(project):
    (project / 'calc.py').write_text('def add(a, b): return a + b\ndef div(a, b): raise ValueError("new")\n')
    c, o = ask(project, 'test_calc.py::test_div'); assert c == 0 and 'different error' in o


def test_new_test_cannot_tell(project):
    (project / 'test_calc.py').write_text((project / 'test_calc.py').read_text() + 'def test_new(): assert 0\n')
    assert ask(project, 'test_calc.py::test_new')[0] == 2


def test_editable_install_does_not_fool_it(project, tmp_path):
    """A meta path hook, as used by editable installs, forces "calc" to load from the changed project."""
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n'); s = tmp_path / 's'; s.mkdir()
    (s / 'sitecustomize.py').write_text(f'import sys, importlib.util as u\nclass F:\n    def find_spec(n, p=None, t=None):\n        if n == "calc": return u.spec_from_file_location(n, {str(project / "calc.py")!r})\nsys.meta_path.insert(0, F)\n')
    c, o = ask(project, 'test_calc.py::test_add', env={**os.environ, 'PYTHONPATH': str(s)}); assert c == 2 and 'still loads your changed code' in o


def test_leaves_the_project_alone(project):
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n'); (project / 'new.txt').write_text('x')
    a = sh(project, 'git', 'status', '--porcelain').stdout; ask(project, 'test_calc.py::test_add')
    assert sh(project, 'git', 'status', '--porcelain').stdout == a and len(sh(project, 'git', 'worktree', 'list').stdout.splitlines()) == 1
