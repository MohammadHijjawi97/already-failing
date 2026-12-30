# "That test was already failing"

A coding agent finishes and says: one test fails, but it was already failing. Is that true? This repository checks the sentence twice: against the logs of public benchmark runs, and against the project's own CI in public pull requests.

One page with all results: [results.pdf](results.pdf).

![The agent blames two old failures. The tool confirms one and rejects the other.](demo.gif)

About 20 seconds. The commands are typed by a script, the output is real.

## Short answer

In the lab, usually true. In real projects, the project's own CI usually says that main was fine.

- **In the lab, 508 of 533 excuses hold up.** The claims name a failing test, the logs show the same test failing on the original code. 1 is false, 24 are undecided.
- **In real pull requests, CI had passed on that very commit in 240 of 276 cases (87%).** These are public pull requests written with Claude Code whose text blames an old failure, one per project.

The two do not contradict each other. A test can fail on the machine where the agent works and pass in CI: a missing library, macOS, no network, an old `.env`. In 116 of the 240 the text itself gives such a reason. For the other 124 nobody can tell from the outside. So the question is not only "is it true", but "on whose machine".

## In the lab

Is 508 of 533 better than chance? On the same 66 tasks, 74% of all tests that were still red in the last test output had been red on the original code (95% range 65 to 82). So a machine that always says "already failing" would be right 74% of the time, the agents were right 95% of the time. These shares count tests and claims. Counted per task, so that no single task weighs more, it is 67% against 86%. And 520 runs on these tasks ended with a red test that passes on the original code. In one of them the final report named that test and wrongly called the failure unrelated.

Did the agent look? In 385 of the 533 cases its own log shows the check on the original code, and 381 of those claims were right. Where it did not show it, 127 of 148.

| data | true | partly true | false | not decided |
|---|--:|--:|--:|--:|
| Study 1: 27,348 runs of 30 models, only reports that name the test (made by 21 of the models) | 508 | - | 1 | 24 |
| Study 2: 67,074 runs, one model (Qwen3-Coder-480B in OpenHands), 1,823 projects | 522 | 15 | 17 | 157 |

Study 2, split by how the project starts:

| tests at the start | runs | excuse true | partly | false | cannot tell |
|---|--:|--:|--:|--:|--:|
| everything green (888 projects) | 23,752 | 0 | 0 | 5 | 11 |
| all others | 43,322 | 522 | 15 | 12 | 146 |

- On green projects the excuse almost disappears: 5 clear cases in 23,752 runs. That is not only because nothing broke: 1,948 of these runs ended with a red test that passes on the original code, and 5 of the 1,948 final reports blamed an old failure.
- In **11 of the 17 false excuses the agent's own log already showed the test (or one of the tests) passing on the original code**, before its edit. The answer was in the log, nobody compared.
- So the sentence is not the thing to judge. The state of your tests before the agent starts is.

## In real pull requests

[Study 3](study_3_pull_requests) asks the project's own CI. GitHub search, random hours between September and December 2026, pull requests that carry the line "Generated with Claude Code" and a phrase such as "pre-existing failure" or "also fails on main". One per project, 441 with GitHub Actions on the commit the agent started from. In 392 of them the text really says that a test fails and that this is old or unrelated.

| | |
|---|--:|
| a test step had run on the start commit | 276 |
| **all test steps passed there** | **240 (87%, 95% range 82 to 90%)** |
| of these, tests ran on the last commit of the pull request too | 225 |
| all passed there as well | 218 (97%) |
| the text names the machine or its setup as the reason | 116 of 240 (48%) |
| the text says anything about CI | 22 of 240 (9%) |

**Compared with pull requests that do not say it.** 504 pull requests with the same line in the text, from random minutes of the same months, other projects, without such a phrase. Tests had run on the start commit in 242 of them, and all had passed in 230 (95%, 95% range 92 to 97%). So main is usually green anyway. With the excuse it is red more often, 13% against 5% (Fisher test p = 0.0021), and still far from "usually".

By the last commit CI was green again in nearly every case. So the agent had mostly not broken the project, and the project had mostly not been broken before. Every test that is red only where the agent works is one it cannot use to check its own change.

A green step does not prove that CI ran the test in question. 120 of the 240 texts name a test. In 29 of them the CI log of the start commit shows a result for it: passed in 27, skipped in 1, failed in 1. The others are not named there, because most test runners only print failures.

## The check

Do not ask the agent. Run the same test on the original code:

```
python was_it_failing.py --base main -- python -m pytest tests/test_x.py::test_name
python was_it_failing.py --base origin/main -- npm test -- login.test.js
```

```
original code (ef8192dc9): passed
your code:                 failed (exit code 1)  E assert -1 == 3
NOT already failing: it passed on the original code, so something after ef8192dc9 broke it
```

`--base` is the last commit before the agent started. It checks that commit out into a temporary git worktree, so your files are not touched. Exit code 0 means the excuse is true: the test fails there too, with the same errors. 1 means it is false. 2 means it cannot tell. Each side runs twice, so a flaky test is not taken for a broken one.

Four traps would make every excuse look true, and the tool answers "cannot tell" for each: a change that the agent has already committed, so that both sides hold it, an editable install that makes the old checkout load your new code, files that git ignores and the old checkout therefore misses (`node_modules`, `.env`), and an error that only your side has, such as a new failure behind an old one. Tests: `pytest test_was_it_failing.py`.

Cheaper still: run the test suite once before the agent starts, and keep the list of red tests.

## Ask the project's own CI

A test can fail on the main branch on your laptop and pass there in CI. This asks GitHub Actions what happened at the commit the agent started from:

```
python ci_said.py --test test_login                # this branch, compared with the main branch
python ci_said.py --repo owner/name --base 1a2b3c  # without a local copy
```

```
  passed  CI / linux / Run tests
test_login in these logs: passed
All 1 test steps passed at 1a2b3c. This test passed there too. The failure is not in the project at that commit. It comes from the change, or from the machine the agent ran on.
```

It needs the GitHub CLI and only reads. Exit code 0: the test steps passed there, 1: one failed, 2: it cannot tell. It finds test steps by their name, so a step called "check" is missed. Tests: `pytest test_ci_said.py`.

## How it was measured

**Confirmed** means that at least one run of the same task saw the same test fail before any edit, or with the edits stashed. **False** means that runs saw it pass on the original code and none saw it fail.

Study 1 ([study_1_named_tests](study_1_named_tests)): final reports that name a failing test and say it is not the agent's fault. 533 claims from 524 runs, 66 Python tasks, 54 repositories ([claims.csv](study_1_named_tests/claims.csv)). 508 confirmed (95%, 95% range 92 to 98, resampling by task), 381 of them in the agent's own log and 127 from other runs of the same task. Where error messages could be compared (213), 211 had the same type of error. The other 25 claims were read: 1 is false (the test passed on the original code in 18 runs, the agent's change broke it), 4 are not really this excuse, and 20 cannot be decided ([list](study_1_named_tests/read_one_by_one.csv)).

Study 2 ([study_2_green_projects](study_2_green_projects)): every sentence in a final report that says a failing test is old or unrelated, whether it names the test or not. A project counts as **green** when the dataset lists no test that already failed, the logs hold at least three test runs on the original code, and not one of them shows a failure. All cases: [excuses.csv](study_2_green_projects/excuses.csv).

Study 3 ([study_3_pull_requests](study_3_pull_requests)): `collect.py` searches, picks the sentences with a word filter, finds the commit where the branch left the main branch and reads the steps of GitHub Actions for it. A step counts as a test step by its name. A language model then read every sentence, without the CI results, and said whether it is this excuse and which reason it gives. `rows.csv` has one row per pull request, without project names, texts or links. `numbers.py` prints every number.

## Limits

- Study 3 sees only what the text says and what CI ran. CI may skip the very test, or not contain it. Test steps with other names are missed. It covers pull requests that say they were made with one tool, Claude Code, and whose authors leave such sentences in the text.
- On green projects a true excuse is impossible by definition, apart from tests that the dataset does not list. The finding there is how rarely the excuse is used, not that it is false.
- Study 2 is one model in one tool. In study 1 the 533 claims come from 21 models.
- A false excuse only counts as false when some run, often the agent's own, saw the test pass on the original code. So "11 of 17 had it in their own log" is partly a result of how they were found.
- One failing run on the original code is enough for "confirmed" in study 1. With the stricter rule of study 2, 4 of the 508 would drop out.
- 41 excuses were first marked false by the script. Reading them left 17: in 17 others the agent admits that its change is the reason or blames what the test expects, in 6 it is thinking aloud in an unfinished run, and one cannot be decided. The labels are in [read_one_by_one.csv](study_2_green_projects/read_one_by_one.csv). The reading in both studies was done with a language model, not by a second person.
- Only the "false" ones were read in full. To check the other side, 40 random cases of the 522 were read the same way: all 40 are this excuse, and in one the test was unstable on the original code (4 runs saw it fail, 7 saw it pass).
- Per task the picture is less extreme: over the 66 tasks of study 1 the mean share confirmed is 86%, and ten tasks hold 291 of the 533 claims. "The same test" means the same file and function name, parameters are ignored.
- Excuses repeat: the 522 true ones come from 264 tasks, the 17 false ones from 16.
- Benchmark containers, Python projects. Some tests fail there only because of the setup.

## Correction, 30 December 2026

The first version of `was_it_failing.py` accepted a different error on the original code as proof. A checkout without `node_modules` could then confirm a false excuse. It now answers "cannot tell". Without `--base` it also said "already failing" when the agent had committed its change, because both sides then held the same code. It now always asks for the commit. And it compared only the first error, so an old failure could hide a new one.

Study 2 first said 19 false excuses, 7 of them on green projects. Read once more, one of them admits that the change is the reason, and one blames the order of the tests, which these logs cannot settle. It is 17 and 5.

The first version of study 1 said 497 claims and 479 confirmed. Its script did not read the output of tests that one tool (Cursor) stores in a different place, output stored as an error, and result lines with colour codes. The corrected script finds 36 more claims, 29 of them confirmed. No earlier verdict of "confirmed" changed. Study 2 was run again with the same correction and gave the same numbers.

## Run it again

```
pip install pyarrow
cd study_2_green_projects
python 0_download.py DATA                       # 2.3 GB from Hugging Face
mkdir EXTRACT && python 1_extract.py DATA/openhands.parquet EXTRACT
python 2_judge.py EXTRACT DATA/swer-0.parquet DATA/swer-1.parquet .
python 3_numbers.py EXTRACT DATA/swer-0.parquet DATA/swer-1.parquet .
python 4_red_at_the_end.py EXTRACT DATA/swer-0.parquet DATA/swer-1.parquet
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

Study 3 (needs the GitHub CLI, only reads; the search gives other pull requests when texts change):

```
cd study_3_pull_requests
for stage in search claims ci steps logs control; do python collect.py WORK $stage; done
python rows.py WORK LABELS.json rows.csv        # LABELS.json: your reading of the sentences
python numbers.py
```

Data by Nebius, CC BY 4.0: [SWE-rebench-leaderboard-trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories), [SWE-rebench-openhands-trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories), [SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench). The CSV files of study 1 and 2 are derived from them and quote sentences from the published runs. Related: FeatureArc (arXiv 2610.37434) counted 321 claims of this kind and 23 checks. Code: MIT.
