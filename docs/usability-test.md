# Usability test: using LYNX TRACE without programming

KPI "Usability without programming" cannot be measured automatically. This page is the script for a short observed test. Print it once per participant.

## Who and what

- **Participant**: an architect or façade designer who uses Rhino but does not write code. Not a member of the LYNX TRACE team.
- **Observer**: one person who times and takes notes, and does not help unless the participant is stuck for more than 3 minutes (then note it as an assist).
- **Material**: a computer with Rhino 8, the `lynx-trace` folder, the result `results/synthetic/S2.json` (or an authored model's result), this sheet, and `docs/grasshopper.md` open on screen.

## The task (read it to the participant)

> "Here is the result of reading a building model. Using only the guide on screen, show the building's façades in Rhino as panels 1.5 m wide. Then change the panels to 1.2 m. Then show only the third storey. Finally, tell me the building height and which way the long façade faces."

Do not demonstrate anything first.

## Timer sheet

| Step | Start (mm:ss) | End (mm:ss) | Duration | Completed? (yes / with assist / no) | Assists |
|---|---|---|---|---|---|
| 1. Reader component set up and outlines visible | | | | | |
| 2. Panels at 1.5 m visible | | | | | |
| 3. Panels changed to 1.2 m | | | | | |
| 4. Third storey only (`storey` = 3) | | | | | |
| 5. Height and orientation of the long façade read correctly | | | | | |
| **Total** | | | | | |

Correct answers for S2: height 13.2 m; the long façades face 180 degrees (south) and 0 degrees (north). The `storey` input counts from 1: 0 shows all storeys and 1 to N shows that storey, so the third storey is `storey` = 3, with its outline at 6.6 m.

## Observer's notes

| Time | What the participant did or said | Problem? (wording, step, tool) |
|---|---|---|
| | | |
| | | |
| | | |
| | | |
| | | |

## After the test (ask the participant)

1. On a scale of 1 (very hard) to 5 (very easy), how easy was it? ______
2. What was the hardest step? ______________________________________________
3. Would you use this in a real project? What is missing? ______________________________

## Recording the result

Participant (initials or code, no full name): ______ Role: ______ Rhino version: ______ Date: ______

Report the total time, the steps completed without assist, and the rating. Do not report a single test as a general usability figure.
