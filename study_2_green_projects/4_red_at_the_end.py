"""Is the excuse rare on green projects only because nothing broke there? Counts the runs that ended with a red test which passes on the original code,
and how many of their final reports blamed an old failure (labels after reading, read_one_by_one.csv).
usage: 4_red_at_the_end.py EXTRACT_DIR swer-0.parquet swer-1.parquet"""
import csv, pathlib, runpy, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent; sys.argv = [sys.argv[0], *sys.argv[1:4], tempfile.gettempdir()]
m = runpy.run_path(str(HERE / '2_judge.py'), run_name='judge'); before = m['before']
read = {x['trajectory_id']: x['reading'] for x in csv.DictReader(open(HERE / 'read_one_by_one.csv', encoding='utf-8'))}
G = [r for r in m['R'] if r['inst'] in m['green']]; done = [r for r in G if r['exit'] == 'submit']
red = [r for r in done if r['end']]; broke = [r for r in red if any(before(r['inst'], k) == 'passed' for k in r['end'])]
print(f"green projects: {len(G):,} runs, {len(done):,} finished with a final report, {len(red):,} of them with a red test in the last test output")
print(f"red test that passes on the original code: {len(broke):,} runs, {len({r['repo'] for r in broke})} projects; final reports that blame an old failure: {sum(read.get(r['tid']) == 'false excuse' for r in broke)}")
