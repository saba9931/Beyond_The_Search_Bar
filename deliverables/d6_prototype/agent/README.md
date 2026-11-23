# D6 agent: Measure, Diagnose, Recommend, Draft, Approve, Re-test

A working LangGraph agent that runs the charter loop on data-v1.0 (Sephora India vs Nykaa and Tira).

## Run
```
pip install -r requirements.txt
python agent.py                 # asks you to approve (type R1,R3 / all / none)
python agent.py --auto-approve  # demo mode, no prompt
python agent.py --retest-file new_answers.csv   # compare newly collected answers with the baseline
```
Output goes to `agent_runs/<RUN-id>/`: `report.md`, `diagnosis.csv`, `run_log.jsonl`, `agent_run.json`. `agent_runs/SAMPLE_RUN` is one saved run.

## Stages
1. **Measure**: Sephora/Nykaa/Tira named rate with 95% range; checks the data checksum matches D2.
2. **Diagnose**: gap by app and category (cells with 10+ answers); ranges by resampling whole questions; model-expected rate from the D4 model.
3. **Recommend**: top 5 gaps with action, owner and a check.
4. **Draft**: buying-guide and FAQ outlines using real panel questions.
5. **Human approval**: the run pauses until a person approves. Nothing is approved by the agent.
6. **Re-test**: new answers vs baseline (two-proportion test); without a new file it is a drift check of earlier vs later runs.

## Limits
- Drafts are templates for a human to edit; the agent publishes nothing.
- It does not collect new answers or call any paid service. Fresh answers come in through `--retest-file`.
- Without a new file, the re-test is a drift check, not proof that a fix worked.
- Results are by app, not by exact model version (version is recorded for only some rows).
