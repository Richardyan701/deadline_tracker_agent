# Outline reader accuracy

Made by `eval/run_eval.py` with gemini-3.8-flash on 5 outline(s). Real dates are worked out for Spring 2026 (SPR2026) with the clock frozen at Monday 20 Jul 2026. eval/README.md explains how each score is worked out.

| Outline | Items found (recall) | Items not invented (precision) | Weights correct | Timing correct | Dates correct | Silently wrong dates |
| --- | --- | --- | --- | --- | --- | --- |
| 31250 | 3 of 3 (100%) | 3 of 3 (100%) | 3 of 3 (100%) | 0 of 0 | 0 of 0 | 0 |
| 31265 | 3 of 5 (60%) | 3 of 3 (100%) | 1 of 3 (33%) | 0 of 0 | 0 of 0 | 0 |
| 33130 | 7 of 7 (100%) | 7 of 7 (100%) | 7 of 7 (100%) | 2 of 2 (100%) | 1 of 1 (100%) | 0 |
| 35010 | 5 of 5 (100%) | 5 of 5 (100%) | 5 of 5 (100%) | 0 of 0 | 0 of 0 | 0 |
| 41039 | 8 of 8 (100%) | 8 of 8 (100%) | 8 of 8 (100%) | 4 of 4 (100%) | 0 of 0 | 0 |
| All | 26 of 28 (93%) | 26 of 26 (100%) | 24 of 26 (92%) | 6 of 6 (100%) | 1 of 1 (100%) | 0 |

## 31250

- Missed: none
- Invented: none
- Wrong weight: none
- Wrong timing: none
- Wrong date: none

## 31265

- Missed:
  - Draft and Peer Review Process
  - Design review presentation
- Invented: none
- Wrong weight:
  - "Final Background Report": key 20, found 25.0
  - "Final Presentation": key 30, found 45.0
- Wrong timing: none
- Wrong date: none

## 33130

- Missed: none
- Invented: none
- Wrong weight: none
- Wrong timing: none
- Wrong date: none

## 35010

- Missed: none
- Invented: none
- Wrong weight: none
- Wrong timing:
  - "Basic Skills Test 1": key when=unknown, found when=tutorial
  - "Basic Skills Test 2": key when=unknown, found when=tutorial
  - "Basic Skills Test 3": key when=unknown, found when=tutorial
- Wrong date: none

## 41039

- Missed: none
- Invented: none
- Wrong weight: none
- Wrong timing: none
- Wrong date: none
