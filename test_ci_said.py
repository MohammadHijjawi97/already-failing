import json, sys
import ci_said as c


def fake(steps, log=''):
    def api(path, text=False):
        if '/actions/runs?' in path: return {'workflow_runs': [{'id': 1, 'name': 'CI', 'status': 'completed'}, {'id': 2, 'name': 'slow', 'status': 'in_progress'}]}
        if path.endswith('/logs'): assert text; return log
        return {'jobs': [{'id': 7, 'name': 'linux', 'steps': [{'name': n, 'conclusion': r} for n, r in steps]}]}
    return api


def go(monkeypatch, steps, log='', test=None):
    monkeypatch.setattr(c, 'api', fake(steps, log)); monkeypatch.setattr(sys, 'argv', ['x', '--repo', 'a/b', '--base', 'abc', *(['--test', test] if test else [])]); return c.main()


def test_green(monkeypatch, capsys):
    assert go(monkeypatch, [('Install test tools', 'failure'), ('Run tests', 'success')]) == 0
    assert 'All 1 test steps passed' in capsys.readouterr().out


def test_red(monkeypatch): assert go(monkeypatch, [('Run tests', 'failure')]) == 1


def test_no_test_step(monkeypatch): assert go(monkeypatch, [('Build', 'success'), ('Run tests', 'skipped')]) == 2


def test_named_test(monkeypatch, capsys):
    assert go(monkeypatch, [('Run tests', 'success')], '\x1b[32mtests/test_a.py::test_login PASSED\x1b[0m', 'test_login') == 0
    assert 'This test passed there too' in capsys.readouterr().out


def test_named_test_failed(monkeypatch): assert go(monkeypatch, [('Run tests', 'failure')], 'FAILED tests/test_a.py::test_login - assert 0', 'test_login') == 1


def test_another_test_failed(monkeypatch): assert go(monkeypatch, [('Run tests', 'failure')], 'FAILED test_other\ntest_login PASSED', 'test_login') == 2


def test_no_answer(monkeypatch):
    monkeypatch.setattr(c, 'api', lambda *a: None); monkeypatch.setattr(sys, 'argv', ['x', '--repo', 'a/b', '--base', 'abc']); assert c.main() == 2
