"""Every number quoted in Section IV and Tables I and III of the paper
"Quantum FinOps: A Working Definition and Capability Map from Measured Bills",
computed from the released files.

Usage:  python3 paper_numbers.py <folder of the data release>
Needs:  numpy, pandas, scipy
The Monte Carlo step uses a fixed seed, so every run prints the same numbers.
"""
import json
import math
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
PRICE, O = 1.60, 1.601          # USD per second on ibm_fez; overhead o in seconds
GARNET_CREDITS_PER_S = 0.50


def read(jobs, counts=None, extra=None):
    d = pd.read_csv(f"{ROOT}/{jobs}")
    for f, cols in ((counts, ["workload_id", "counts_json"]), (extra, None)):
        if f:
            e = pd.read_csv(f"{ROOT}/{f}", dtype=str)
            d = d.merge(e[cols] if cols else e, on="workload_id", how="left")
    return d


ibm = read("ibm_dataset/ibm_fez_jobs.csv", "ibm_dataset/ibm_fez_counts.csv")
iqm = read("iqm_dataset/iqm_garnet_jobs.csv", "iqm_dataset/iqm_garnet_counts.csv")
rig = read("rigetti_dataset/openquantum_cepheus_jobs.csv",
           extra="rigetti_dataset/openquantum_cepheus_submission_path.csv")
ibm = ibm.sort_values("submission_order").reset_index(drop=True)
print(f"jobs: ibm_fez {len(ibm)}, Garnet {len(iqm)}, Cepheus {len(rig)}")

# --- IV-A, IV-B: execution share and unit cost on ibm_fez ---------------------
b = ibm.assign(share=ibm.qpu_s / ibm.billed_usage_s)
print("\nibm_fez execution share of billed usage, by shots:")
print(b.groupby("shots").share.agg(["min", "median", "max"]).round(4))
print("ibm_fez USD per 1,000 shots:",
      (b.groupby("shots").billed_usage_s.mean() * PRICE / b.groupby("shots").shots.first() * 1000)
      .round(2).to_dict())

# --- What the bills can tell apart -------------------------------------------
print("\nibm_fez billed usage levels:", b.billed_usage_s.value_counts().sort_index().to_dict())
shots_rule = np.where(b.shots >= 2000, 3, 2)
print("rule on shots alone (3 s at 2,000 shots, else 2 s) gives the right bill for",
      int((shots_rule == b.billed_usage_s).sum()), "jobs")
print("Open Quantum: deductions", rig.credits_used.value_counts().to_dict(),
      "| quotes", rig.quoted_spark_credits.value_counts().to_dict(),
      "| deductions equal to their quote:",
      int((rig.credits_used == rig.quoted_spark_credits).sum()), "of", int(rig.credits_used.notna().sum()))

# --- IV-C: time model fitted without the circuit it prices --------------------
N, D = b.shots.values.astype(float), b.isa_depth.values.astype(float)
T, B = b.qpu_s.values, b.billed_usage_s.values.astype(float)


def fit(idx):        # T = N (a + b D), least squares without intercept
    coef, *_ = np.linalg.lstsq(np.column_stack([N[idx], N[idx] * D[idx]]), T[idx], rcond=None)
    return coef


t_hat = np.empty_like(T)
bill_model = np.empty_like(T)
o_hat = []
for c in b.circuit_id.unique():
    te = (b.circuit_id == c).values
    tr = np.where(~te)[0]
    a, k = fit(tr)
    lo, hi = np.max(B[tr] - 1 - T[tr]), np.min(B[tr] - T[tr])   # o in (lo, hi] if usage is rounded up
    t_hat[te] = N[te] * (a + k * D[te])
    bill_model[te] = np.ceil((lo + hi) / 2 + t_hat[te])
    o_hat.append((lo + hi) / 2)
print("\noverhead o from all 100 jobs: (%.3f, %.3f] s if usage is rounded up, [%.3f, %.3f) s if rounded "
      "to the nearest second" % (np.max(B - 1 - T), np.min(B - T), np.max(B - 0.5 - T), np.min(B + 0.5 - T)))
print("median compiled depth of the ibm_fez jobs (Fig. 1):", float(np.median(D)))
a_all, k_all = fit(np.arange(len(T)))
print("\ntime model on all jobs: a = %.1f us, b = %.4f us; leave-one-circuit-out o = %.3f-%.3f s"
      % (a_all * 1e6, k_all * 1e6, min(o_hat), max(o_hat)))
print("leave-one-circuit-out: right bills %d of 100; largest error in T %.2f ms; "
      "smallest margin to the next step %.3f s"
      % ((bill_model == B).sum(), np.max(np.abs(t_hat - T)) * 1e3, np.min(np.ceil(O + T) - (O + T))))

methods = {
    "reported usage (valuation)": B,
    "execution time x price": T,
    "IBM rule of thumb": 2 + 0.00035 * N,
    "  rounded up per job": np.ceil(2 + 0.00035 * N),
    "IBM usage estimate": b.provider_estimate_s.values,
    "  rounded up per job ": np.ceil(b.provider_estimate_s.values),
    "time model (held-out circuit) and rule": bill_model,
}
print("\nTable I: forecasts of the bill of the 100 ibm_fez jobs")
for name, sec in methods.items():
    usd = (sec * PRICE).sum()
    print(f"  {name:40s} USD {usd:7.2f}  {100 * (usd / (B.sum() * PRICE) - 1):+6.1f} %  "
          f"sum|job error| {(np.abs(sec - B) * PRICE).sum():6.2f}  right bills {int(np.isclose(sec, B).sum())}")
print("ibm_fez billed seconds:", B.sum(), "= %.1f %% of the 600 s Open Plan window" % (100 * B.sum() / 600))

LIMIT = 100.0
print(f"\nSpending limit of USD {LIMIT:.0f}, applied in submission order: each job's forecast is deducted "
      "when it is created, and a job that would exceed the limit is rejected")
for name, key in (("execution time x price", "execution time x price"),
                  ("IBM usage estimate", "IBM usage estimate"),
                  ("IBM usage estimate, rounded up", "  rounded up per job "),
                  ("IBM rule of thumb, rounded up", "  rounded up per job"),
                  ("time model and rule", "time model (held-out circuit) and rule")):
    committed = spent = 0.0
    admitted = 0
    for f, actual in zip(methods[key] * PRICE, B * PRICE):
        if committed + f <= LIMIT + 1e-9:
            committed += f
            spent += actual
            admitted += 1
    print(f"  {name:32s} admitted {admitted:3d} jobs, real bill USD {spent:7.2f} "
          f"({100 * spent / LIMIT:5.1f} % of the limit)")

# --- IV-A, IV-B, IV-D: Garnet --------------------------------------------------
g = iqm.assign(bill_s=np.ceil(iqm.qpu_s))
g["credits"] = GARNET_CREDITS_PER_S * g.bill_s
g["share"] = g.qpu_s / g.bill_s
print("\nGarnet median execution share, by shots:", g.groupby("shots").share.median().round(3).to_dict())
print("Garnet median credits per 1,000 shots:",
      (g.credits / g.shots * 1000).groupby(g.shots).median().to_dict())
print("Garnet credits: rule %.2f, execution time x price %.2f"
      % (g.credits.sum(), GARNET_CREDITS_PER_S * g.qpu_s.sum()))
high = g[g.qpu_s > 1]
print("Garnet jobs above 1 s:\n", high[["benchmark", "circuit_size", "shots", "qpu_s", "queue_s", "credits"]]
      .to_string(index=False))
extra = (high.credits - GARNET_CREDITS_PER_S).sum()
print("extra credits %.2f = %.1f %% of the total" % (extra, 100 * extra / g.credits.sum()))
for q in (5, 15):   # Garnet time fit of the thesis: T = 64 + 10.2 Q + 0.309 N ms
    print("Garnet first step at Q=%d: %d shots" % (q, math.floor((1000 - 64 - 10.2 * q) / 0.309)))

# --- Open Quantum tariff ---------------------------------------------------------
for n in (100, 500, 1000, 2000):
    amount = 0.18 + 0.000255 * n
    print("Open Quantum N=%d: tariff %.4f, %d credit, factor %.2f, %.2f credits per 1,000 shots"
          % (n, amount, math.ceil(amount), math.ceil(amount) / amount, math.ceil(amount) / n * 1000))
print("Open Quantum first credit covers up to %d shots" % math.floor((1 - 0.18) / 0.000255))
for dev, per_shot in (("Garnet", 0.00145), ("Cepheus", 0.000425)):   # Braket list prices: USD 0.30 per task
    unit = {n: (0.30 + per_shot * n) / n * 1000 for n in (100, 2000)}
    print("Braket %s: USD per 1,000 shots %.3f at 100 and %.3f at 2,000 shots, a factor of %.1f"
          % (dev, unit[100], unit[2000], unit[100] / unit[2000]))

# --- IV-F: value of a job ----------------------------------------------------------
rng = np.random.default_rng(20261208)


def pooled_counts(jobs):
    out = {}
    for cj in jobs.counts_json:
        for k, v in json.loads(cj).items():
            out[k] = out.get(k, 0) + v
    return out


def shots_for_99_bv(pooled, secret, reps=200000):
    """Smallest odd N for which a bitwise majority over N shots recovers the secret with p >= 0.99."""
    keys = list(pooled)
    p = np.array([pooled[k] for k in keys], float)
    p /= p.sum()
    bits = np.array([[int(ch) for ch in k] for k in keys])
    target = np.array([int(ch) for ch in secret])
    for n in range(1, 41, 2):
        ok = np.mean([((bits[rng.choice(len(keys), size=(reps // 4, n), p=p)].sum(axis=1) * 2 > n)
                       .astype(int) == target).all(axis=1).mean() for _ in range(4)])
        if ok >= 0.99:
            return n, ok


def shots_for_99_dj(q_zero):
    """Smallest odd N for which a majority of N shots is non-zero (the balanced answer) with p >= 0.99."""
    for n in range(1, 41, 2):
        ok = sum(math.comb(n, k) * (1 - q_zero) ** k * q_zero ** (n - k) for k in range(n // 2 + 1, n + 1))
        if ok >= 0.99:
            return n, ok


print("\nShots for a 99 %-correct answer (four jobs of each circuit pooled):")
rows, pvals = [], []
for dev, d in (("ibm_fez", ibm), ("Garnet", iqm)):
    for cid, jobs in d[d.benchmark.isin(["bv", "dj"])].groupby("circuit_id"):
        pc = pooled_counts(jobs)
        n = len(next(iter(pc)))
        modal = max(pc, key=pc.get)
        if cid.startswith("bv"):
            n99, ok = shots_for_99_bv(pc, modal)
        else:
            n99, ok = shots_for_99_dj(pc.get("0" * n, 0) / sum(pc.values()))
        rows.append(dict(device=dev, circuit=cid, secret_or_answer=modal if cid.startswith("bv") else "non-zero",
                         shots_for_99=n99, p=round(ok, 4)))
        succ, tot = [], []
        for cj in jobs.counts_json:
            c = json.loads(cj)
            t = sum(c.values())
            succ.append(c.get(modal, 0) if cid.startswith("bv") else t - c.get("0" * n, 0))
            tot.append(t)
        table = np.array([succ, np.array(tot) - np.array(succ)])
        if table.min() > 0:
            pvals.append(stats.chi2_contingency(table)[1])
S = pd.DataFrame(rows)
bv_secret = S[S.circuit.str.startswith("bv")].pivot(index="circuit", columns="device", values="secret_or_answer")
print("BV modal outcome equal on both devices:", bool((bv_secret.ibm_fez == bv_secret.Garnet).all()))
print(S.groupby([S.circuit.str[:2], "device"]).shots_for_99.agg(["min", "max"]))
print("smallest probability at those shot counts: %.4f" % S.p.min())
print("four jobs of a circuit differ in success rate (chi-square): %d testable, smallest p %.3f"
      % (len(pvals), min(pvals)))
kk = ibm[ibm.benchmark.isin(["bv", "dj"])]
print("ibm_fez: longest BV/DJ execution time at 100 shots %.4f s -> any job of <= 100 shots is billed "
      "ceil(o + T) = 2 s = USD %.2f" % (kk[kk.shots == 100].qpu_s.max(), 2 * PRICE))
kq = g[g.benchmark.isin(["bv", "dj"])]
print("Garnet: longest BV/DJ execution time at 100 shots %.4f s -> 1 s = %.2f credits"
      % (kq[kq.shots == 100].qpu_s.max(), GARNET_CREDITS_PER_S))
print("four jobs per BV/DJ circuit cost: ibm_fez USD", sorted(set(kk.groupby("circuit_id").billed_usage_s.sum() * PRICE)),
      "| Garnet credits", sorted(set(kq.groupby("circuit_id").credits.sum())))


def outcome_stats(cj):
    c = json.loads(cj)
    n = len(next(iter(c)))
    t = sum(c.values())
    return pd.Series(dict(n_meas=n, p0=c.get("0" * n, 0) / t, p1=c.get("1" * n, 0) / t,
                          ones=sum(k.count("1") * v for k, v in c.items()) / t / n))


ideal_p0 = {"bv": lambda n: 0.0, "dj": lambda n: 0.0, "ghz": lambda n: 0.5,
            "qft": lambda n: 2.0 ** -n, "graphstate": lambda n: 2.0 ** -n}
r = pd.concat([rig, rig.counts_json.apply(outcome_stats)], axis=1)
r["ideal_p0"] = [ideal_p0[bm](n) for bm, n in zip(r.benchmark, r.n_meas)]
low = r[r.submission_call == "prepare_job + create_job"].copy()
hi_ = r[r.submission_call == "backend.run"]
x, y = low.n_meas.values.astype(float), np.log(low.p0.values)
e = 1 - math.exp((x @ y) / (x @ x))
print("\nCepheus: jobs by submission call", r.submission_call.value_counts().to_dict())
print("prepare_job + create_job jobs: all-zero share %.3f-%.3f (median %.3f); an ideal device gives at most "
      "%.2f (GHZ) and %.4f for the others"
      % (low.p0.min(), low.p0.max(), low.p0.median(), low.ideal_p0.max(),
         low[low.benchmark != "ghz"].ideal_p0.max()))
print("  share of 1s per measured bit: median %.3f, max %.3f; GHZ all-ones share: max %.4f (ideal 0.5)"
      % (low.ones.median(), low.ones.max(), low[low.benchmark == "ghz"].p1.max()))
print("  idle-qubit readout model (each bit reads 1 with probability e): e = %.4f, mean |error| of the "
      "all-zero share %.3f" % (e, np.mean(np.abs((1 - e) ** low.n_meas - low.p0))))
print("  quotes %d of %d at 1 credit; deductions on record %d, equal to their quote: %s"
      % (int((low.quoted_spark_credits == 1).sum()), len(low), int(low.credits_used.notna().sum()),
         bool((low.credits_used.dropna() == low.quoted_spark_credits[low.credits_used.notna()]).all())))
print("backend.run jobs:\n", hi_[["workload_id", "n_meas", "p0", "ones"]].round(3).to_string(index=False))
low["sub"] = pd.to_datetime(low.submitted_at_server, utc=True)
low["done"] = pd.to_datetime(low.completed_poll_time, utc=True)
first = low.done.min()
later = low[low["sub"] > first]
waves = (low.sort_values("sub")["sub"].diff().dt.total_seconds().fillna(0) > 600).cumsum()
print("  submitted in %d waves; first result back %s; jobs submitted after it: %d, deductions among them: %d"
      % (waves.nunique(), first, len(later), int(later.credits_used.notna().sum())))

# --- Table III: QFT, 15 qubits, 1,000 shots ------------------------------------------------
e_ibm = ibm[(ibm.benchmark == "qft") & (ibm.circuit_size == 15) & (ibm.shots == 1000)].iloc[0]
e_iqm = iqm[(iqm.benchmark == "qft") & (iqm.circuit_size == 15) & (iqm.shots == 1000)].iloc[0]
e_oq = rig[(rig.benchmark == "qft") & (rig.logical_qubits == 15) & (rig.shots == 1000)].iloc[0]
print("\nTable III: ibm_fez T %.3f s, usage %d s, estimate %.2f s, margin %.3f s"
      % (e_ibm.qpu_s, e_ibm.billed_usage_s, e_ibm.provider_estimate_s, 2 - O - e_ibm.qpu_s))
print("  Garnet T %.3f s, margin %.3f s; Open Quantum quote %s, deduction %s, %d shots left in the first credit"
      % (e_iqm.qpu_s, 1 - e_iqm.qpu_s, e_oq.quoted_spark_credits, e_oq.credits_used,
         math.floor((1 - 0.18) / 0.000255) - 1000))
