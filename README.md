# "That test was already failing"

A coding agent finishes and says: one test fails, but it was already failing. Is that true? This repository checks the sentence against the logs: the same test, on the original code.

One page with all results: [results.pdf](results.pdf).

## Short answer

Nearly always true (479 of 479 and 522 of 556 cases that could be decided), as long as the project really starts with failing tests. In projects where everything starts green, agents rarely say it, and when they do it is false.

| data | true | partly true | false | cannot tell |
|---|--:|--:|--:|--:|
| Study 1: 27,348 runs, 18 models, only reports that name the test | 479 | - | 0 | 18 |
| Study 2: 67,074 runs, one model (Qwen3-Coder-480B in OpenHands), 1,823 projects | 522 | 15 | 19 | 156 |

Study 2, split by how the project starts:

| tests at the start | runs | excuse true | partly | false | cannot tell |
|---|--:|--:|--:|--:|--:|
| everything green (888 projects) | 23,752 | 0 | 0 | 7 | 10 |
| all others | 43,322 | 522 | 15 | 12 | 146 |

- On green projects the excuse almost disappears: 7 clear cases in 23,752 runs, all 7 false.
- In **12 of the 19 false excuses the agent's own log already showed the test (or one of the tests) passing on the original code**, before its edit. The answer was in the log, nobody compared.
- So the sentence is not the thing to judge. The state of your tests before the agent starts is.

## The check

Do not ask the agent. Run the same test on the original code:

```
python was_it_failing.py -- python -m pytest tests/test_x.py::test_name
python was_it_failing.py --base origin/main -- npm test
```

```
original code (ef8192dc9): passed
your code:                 failed (exit code 1)  E assert -1 == 3
NOT already failing: it passed on the original code, so the change broke it
```

It checks the original commit out into a temporary git worktree, so your files are not touched. Exit code 0 means the excuse is true, 1 means it is false, 2 means it cannot tell. It also refuses to answer when an editable install makes the old checkout load your new code, a trap that would make every excuse look true. Tests: `pytest test_was_it_failing.py`.

Cheaper still: run the test suite once before the agent starts, and keep the list of red tests.

## How it was measured

**Confirmed** means that at least one run of the same task saw the same test fail before any edit, or with the edits stashed. **False** means that runs saw it pass on the original code and none saw it fail.

Study 1 ([study_1_named_tests](study_1_named_tests)): final reports that name a failing test and say it is not the agent's fault. 497 claims from 489 runs, 63 Python tasks, 51 repositories. 479 confirmed (96%, 95% range 93 to 98, resampling by task), 330 of them in the agent's own log. 18 could not be decided. Where error messages could be compared (194), 192 had the same type of error.

Study 2 ([study_2_green_projects](study_2_green_projects)): every sentence in a final report that says a failing test is old or unrelated, whether it names the test or not. A project counts as **green** when the dataset lists no test that already failed, the logs hold at least three test runs on the original code, and not one of them shows a failure. All cases: [excuses.csv](study_2_green_projects/excuses.csv).

## Limits

- On green projects a true excuse is impossible by definition, apart from tests that the dataset does not list. The finding there is how rarely the excuse is used, not that it is false.
- Study 2 is one model in one tool. Study 1 has 18 models.
- 41 excuses were first marked false by the script. Reading them left 19: in 16 the agent admits that its change is the reason or blames what the test expects, and in 6 it is thinking aloud in an unfinished run. The labels are in [read_one_by_one.csv](study_2_green_projects/read_one_by_one.csv). The reading in both studies was done with a language model, not by a second person.
- Excuses repeat: the 522 true ones come from 264 tasks, the 19 false ones from 17.
- Benchmark containers, Python projects. Some tests fail there only because of the setup.

## Run it again

```
pip install pyarrow
cd study_2_green_projects
python 0_download.py DATA                       # 2.3 GB from Hugging Face
mkdir EXTRACT && python 1_extract.py DATA/openhands.parquet EXTRACT
python 2_judge.py EXTRACT DATA/swer-0.parquet DATA/swer-1.parquet .
python 3_numbers.py EXTRACT DATA/swer-0.parquet DATA/swer-1.parquet .
```

Study 1 (0.67 GB):

```
cd study_1_named_tests
python 1_download.py DATA
python extract.py DATA claims.json
python 3_official_lists.py
python 4_baseline.py DATA claims.json base.json
python 5_match.py
python 6_numbers.py
```

Data by Nebius, CC BY 4.0: [SWE-rebench-leaderboard-trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories), [SWE-rebench-openhands-trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories), [SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench). The CSV files here are derived from them and quote sentences from the published runs. Related: FeatureArc (arXiv 2610.37434) counted 321 claims of this kind and 23 checks. Code: MIT.
