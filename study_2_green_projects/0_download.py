"""Fetch the data (2.3 GB). usage: 0_download.py DATA_DIR"""
import pathlib, sys, urllib.request
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); H = 'https://huggingface.co/datasets/nebius/'
for u, n in (('SWE-rebench-openhands-trajectories/resolve/main/trajectories.parquet', 'openhands.parquet'), ('SWE-rebench/resolve/main/data/test-00000-of-00002.parquet', 'swer-0.parquet'), ('SWE-rebench/resolve/main/data/test-00001-of-00002.parquet', 'swer-1.parquet')):
    if not (out / n).exists(): urllib.request.urlretrieve(H + u, out / (n + '.part')); (out / (n + '.part')).rename(out / n)
    print(n, (out / n).stat().st_size)
