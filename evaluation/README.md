# Evaluation data

Keep raw trial logs in `data/logs/` (not committed by default). Do not overwrite raw observations.

The initial CSV summary script expects:

```csv
trial_id,method,ranked_pile_indices,target_pile_indices,predicted_area_mm2,total_area_mm2
T001,static,0;2;1,2,90000,120000
T001,temporal,2;0;1,2,45000,120000
```

Run:

```powershell
python -m evaluation.evaluate_csv data/logs/trials.csv --k 3
```

The example values above are format examples only, not experimental results.
