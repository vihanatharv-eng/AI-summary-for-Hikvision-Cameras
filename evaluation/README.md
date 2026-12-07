# Simulation-based evaluation

`simulate.py` generates one simulated day for four cameras (1280x720, one frame
every 15 minutes from 06:00 to 23:00) with known ground truth: people, vehicles
and animals appearing, leaving or moving, plus nuisance effects (daylight change
with camera auto-exposure, sensor noise, room lights at 18:30, infrared night
mode at 18:45, a slowly moving shadow). Every frame pair is passed through the
same change detector as `ultimate_summary.py` (21x21 Gaussian blur, tau = 25,
theta = 3000), and precision, recall, F1, frame reduction, a threshold sweep and
the detection time are written to `out/sim_results.json`.

`summary.py` prints the results and an estimate of the daily GPT-4o cost
(85 tokens per low-detail image, USD 2.50 / 10.00 per 1M input / output tokens).

```
python evaluation/simulate.py
python evaluation/summary.py
```

The run is deterministic (fixed random seeds). For an evaluation on real
footage, use `report_run.py` in the repository root.
