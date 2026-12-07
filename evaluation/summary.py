import json
R = json.load(open(__import__("pathlib").Path(__file__).with_name("out") / "sim_results.json"))
m = R["theta3000"]
PIN, POUT = 2.50, 10.00            # USD per 1M tokens (GPT-4o, published rate)
IMG, PROMPT, OUT1 = 85, 45, 30     # low-detail image tokens, event prompt, one-sentence reply
SUM_BASE, SUM_PER_EVENT, SUM_OUT = 100, 25, 250
def cost(n):
    ev = n * ((IMG + PROMPT) * PIN + OUT1 * POUT) / 1e6
    sm = ((SUM_BASE + SUM_PER_EVENT * n) * PIN + SUM_OUT * POUT) / 1e6
    return ev + sm
filt, allf = cost(m["sent"]), cost(R["frames_total"])
res = {"sent": m["sent"], "all": R["frames_total"], "cost_filtered_day": round(filt, 4), "cost_all_day": round(allf, 4),
       "cost_filtered_month": round(30 * filt, 2), "cost_all_month": round(30 * allf, 2), "saving_percent": round(100 * (1 - filt / allf), 1)}
json.dump(res, open(__import__("pathlib").Path(__file__).with_name("out") / "cost.json", "w"), indent=1)
lines = [
    "$ python evaluation/simulate.py && python evaluation/summary.py",
    f"Simulated day: 4 cameras, 1280x720, 06:00-23:00 every 15 min",
    f"Frames generated: {R['frames_total']}   compared: {R['compared']}   true events: {R['true_events']}",
    f"Detector: blur 21x21, tau = 25, theta = 3000 (same as ultimate_summary.py)",
    "",
    f"Flagged (sent to GPT-4o): {m['sent']}   frame reduction: {R['reduction_percent']}%",
    f"TP = {m['TP']}   FP = {m['FP']}   FN = {m['FN']}   TN = {m['TN']}",
    f"Precision = {m['precision']:.3f}   Recall = {m['recall']:.3f}   F1 = {m['f1']:.3f}",
    f"False positives by cause: {R['fp_causes']}",
    f"Change detection time: mean {R['detect_ms_mean']} ms, p95 {R['detect_ms_p95']} ms per frame pair",
    "",
    "Per camera   true events  flagged   TP  FP  FN",
] + [f"  {ch}          {v['events_true']:>3}        {v['flagged']:>3}     {v['TP']:>3} {v['FP']:>3} {v['FN']:>3}" for ch, v in R["per_camera"].items()] + [
    "",
    f"Estimated GPT-4o cost/day: filtered ${filt:.3f}  vs  all frames ${allf:.3f}  (saving {res['saving_percent']}%)",
]
open(__import__("pathlib").Path(__file__).with_name("out") / "console.txt", "w").write("\n".join(lines))
print("\n".join(lines))
