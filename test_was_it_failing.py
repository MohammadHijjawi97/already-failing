"""The check, tested on small projects where the right answer is known."""
import os, pathlib, subprocess, sys, pytest
TOOL = pathlib.Path(__file__).with_name('was_it_failing.py')


def sh(d, *a): return subprocess.run(a, cwd=d, check=True, capture_output=True, text=True, env={**os.environ, 'GIT_AUTHOR_NAME': 'a', 'GIT_AUTHOR_EMAIL': 'a@example.com', 'GIT_COMMITTER_NAME': 'a', 'GIT_COMMITTER_EMAIL': 'a@example.com'})


@pytest.fixture
def project(tmp_path):
    d = tmp_path / 'p'; d.mkdir(); (d / 'calc.py').write_text('def add(a, b): return a + b\ndef div(a, b): return a // b\n')
    (d / 'test_calc.py').write_text('from calc import add, div\ndef test_add(): assert add(1, 2) == 3\ndef test_div(): assert div(1, 2) == 0.5\n')
    sh(d, 'git', 'init', '-q', '-b', 'main'); sh(d, 'git', 'add', '-A'); sh(d, 'git', 'commit', '-qm', 'start'); return d


def ask(d, test, *opt, env=None, base='HEAD'):
    p = subprocess.run([sys.executable, str(TOOL), *(['--base', base] if base else []), *opt, '--', sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', test], cwd=d, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def test_true_excuse(project):
    (project / 'calc.py').write_text('def add(a, b): return b + a\ndef div(a, b): return a // b\n')
    assert ask(project, 'test_calc.py::test_div')[0] == 0


def test_false_excuse(project):
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n')
    c, o = ask(project, 'test_calc.py::test_add'); assert c == 1 and 'broke it' in o


def test_committed_change_needs_base(project):
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n'); sh(project, 'git', 'commit', '-qam', 'break')
    assert ask(project, 'test_calc.py::test_add', base='HEAD~1')[0] == 1


def test_nothing_changed_is_no_alibi(project):
    """The agent has committed its change. Both sides would hold it and fail the same way."""
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n'); sh(project, 'git', 'commit', '-qam', 'break')
    c, o = ask(project, 'test_calc.py::test_add'); assert c == 2 and 'If the agent has committed' in o


def test_base_must_be_named(project):
    (project / 'notes.txt').write_text('later'); c, o = ask(project, 'test_calc.py::test_add', base=None); assert c == 2 and '--base' in o and 'start' in o


def test_old_failure_does_not_hide_a_new_one(project):
    """The whole file: test_div was red before, the change breaks test_add as well."""
    (project / 'calc.py').write_text('def add(a, b): return a - b\ndef div(a, b): return a // b\n')
    c, o = ask(project, 'test_calc.py'); assert c == 2 and 'only in your code' in o


def test_moved_line_is_the_same_error(project):
    (project / 'test_calc.py').write_text('# a new line\n' + (project / 'test_calc.py').read_text()); assert ask(project, 'test_calc.py::test_div')[0] == 0


def test_same_test_other_error(project):
    (project / 'calc.py').write_text('def add(a, b): return a + b\ndef div(a, b): raise ValueError("new")\n')
    c, o = ask(project, 'test_calc.py::test_div'); assert c == 2 and 'not with the same errors' in o


def run_script(d, *opt):
    p = subprocess.run([sys.executable, str(TOOL), '--base', 'HEAD', *opt, '--', sys.executable, 'run_tests.py'], cwd=d, capture_output=True, text=True); return p.returncode, p.stdout + p.stderr


def test_missing_ignored_files_are_no_alibi(project):
    """Like npm test without node_modules: the original checkout fails only because git ignores a folder it needs."""
    (project / '.gitignore').write_text('deps/\n'); (project / 'run_tests.py').write_text('import sys; sys.path.insert(0, "deps")\nimport helper\nfrom calc import add\nassert add(1, 2) == 3, "add is broken"\n')
    sh(project, 'git', 'add', '-A'); sh(project, 'git', 'commit', '-qm', 'runner'); (project / 'deps').mkdir(); (project / 'deps/helper.py').write_text('')
    (project / 'calc.py').write_text('def add(a, b): return a - b\n')
    c, o = run_script(project); assert c == 2 and 'git ignores' in o


def test_no_error_line_cannot_tell(project):
    (project / 'run_tests.py').write_text('raise SystemExit(1)\n'); sh(project, 'git', 'add', '-A'); sh(project, 'git', 'commit', '-qm', 'runner'); (project / 'calc.py').write_text('x = 1\n')
    assert run_script(project)[0] == 2


def test_flaky_cannot_tell(project, tmp_path):
    n = tmp_path / 'n'; n.write_text('0')
    (project / 'run_tests.py').write_text(f'import pathlib\np = pathlib.Path({str(n)!r}); i = int(p.read_text()); p.write_text(str(i + 1))\nassert i % 2, "Error: sometimes"\n')
    sh(project, 'git', 'add', '-A'); sh(project, 'git', 'commit', '-qm', 'runner'); (project / 'calc.py').write_text('x = 1\n'); c, o = run_script(project); assert c == 2 and 'flaky' in o


def test_same_error_in_another_folder(project):
    """The folder of the original checkout is part of the message, and that alone is not a different error."""
    (project / 'run_tests.py').write_text('import pathlib\nraise ValueError(f"bad file {pathlib.Path(__file__).resolve().parent}")\n')
    sh(project, 'git', 'add', '-A'); sh(project, 'git', 'commit', '-qm', 'runner'); (project / 'calc.py').write_text('x = 1\n'); assert run_script(project)[0] == 0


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
