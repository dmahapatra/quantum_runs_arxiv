# Data for "Quantum FinOps: A Working Definition and Capability Map from Measured Bills"

Job records and billing data behind the paper by D. Mahapatra. Repository:
[dmahapatra/quantum_runs_arxiv](https://github.com/dmahapatra/quantum_runs_arxiv).

The files hold the values recorded by the runs and by the providers' exports. Nothing was rounded,
filtered or recomputed. The only changes are the replaced identifiers listed under "What was changed".

## Contents

| File | Rows | What it holds | Source |
|---|---|---|---|
| `paper_datasets/ibm_fez_jobs.csv` | 100 | One row per job on IBM `ibm_fez` (IBM Quantum Platform, Open Plan): circuit and compiled circuit, timestamps, circuit execution time, reported usage, IBM's usage estimate | thesis pipeline dataset `ibm.csv` |
| `paper_datasets/iqm_garnet_jobs.csv` | 100 | One row per executed job on IQM Garnet (IQM Resonance): timing fields, QPU execution time, calibration set | `iqm.csv` |
| `paper_datasets/openquantum_cepheus_jobs.csv` | 50 | One row per workload on Rigetti Cepheus-1-108Q through Open Quantum: quote, credits used, counts | `rigetti.csv` |
| `paper_datasets/submission_attempts.csv` | 299 | Every submission attempt, executed or not, including the 49 IQM submissions that were declined and resubmitted | `attempts.csv` |
| `raw_provider_exports/ibm_fez_summary.csv` | 100 | Export written by the IBM run script, before timing fields were recovered from the job records | `Model_Inputs/ibm_summary.csv` |
| `raw_provider_exports/iqm_garnet_summary_1.csv`, `_2.csv`, `_3.csv` | 100, 1, 47 | Exports of the three IQM run batches, before the executed jobs were selected | `Model_Inputs/iqm1_summary.csv` to `iqm3_summary.csv` |
| `raw_provider_exports/openquantum_cepheus_summary.csv` | 50 | Export written by the Open Quantum run script | `Model_Inputs/rigetti_summary.csv` |
| `aws_braket/braket_tasks.csv` | 3 | The three Amazon Braket tasks of 6 December 2026: Rigetti Cepheus-1-108Q (100 shots) and the SV1 simulator (100 and 1,000 shots); metadata, OpenQASM program, compiled program, counts | the tasks' `results.json` |
| `aws_braket/braket_task_measurements.csv` | 1,200 | Every measured shot of the three tasks | the tasks' `results.json` |
| `aws_braket/braket_billing_rows_focus_1_2.csv` | 7 | All Amazon Braket rows of the account's FOCUS 1.2 export run at 2026-12-06T16:38:34Z, with all 60 columns | AWS Data Exports |
| `aws_braket/braket_billing_rows_cur_2_0.csv` | 7 | The same rows in the CUR 2.0 export, with all 145 columns | AWS Data Exports |
| `aws_braket/billing_export_runs.csv` | 4 | Each export run, its row count, and how many Braket rows and rows of each task it held | export manifests and files |
| `REDACTIONS.csv` | 16 | Every column in which a value was replaced, with the number of cells | this cleaning |
| `scripts/paper_numbers.py` | - | Computes every number in Section IV and Tables I and III of the paper from these files: `python3 scripts/paper_numbers.py .` (needs numpy, pandas and scipy) | - |

## What was changed

- **AWS identifiers:** the sensitive data has been masked with `<AWS_ACCOUNT_ID>`, `<AWS_ACCOUNT_NAME>`, `<CREDIT_ID>` and `<SUBSCRIPTION_ID>`. They
  occur in the account columns, the task ARNs and the credit descriptions.
- **AWS exports:** only the Amazon Braket rows are included. The rows of the account's other services
  are left out.

## Notes for use

- Times are UTC. Durations are in seconds unless the column name says otherwise
  (`circuits_execution_time_ns` in nanoseconds, `simulator_execution_duration_ms` in milliseconds).
- `ibm_fez_jobs.csv`: `qpu_s` is the circuit execution time (`circuits_execution_time_ns` / 10^9);
  `billed_usage_s` is the usage IBM reported, in whole seconds (equal to `usage_seconds`);
  `provider_estimate_s` is IBM's usage estimate (`usage_estimation_quantum_seconds`).
- `iqm_garnet_jobs.csv`: `qpu_s` equals `qpu_execution_seconds`.
- `openquantum_cepheus_jobs.csv`: `quoted_spark_credits` is the quote returned before submission and
  `credits_used` the credits deducted.
- All jobs ran on free plans, free credits or promotional credits; no money was paid. Dollar amounts in
  the AWS files are list prices.
- Read `bitstring` and the keys of `counts_json` as text, to keep leading zeros. Bit order follows
  `measured_qubits`.
- The CUR 2.0 manifest gives no run time; its file was written at about 16:47 UTC on 6 December 2026.
- `pricing_rate_id`, `SkuId` and `SkuPriceId` are identifiers from AWS's public price list.

## Citation

- If you use or discuss the paper, please cite: D. Mahapatra and D. Bhattacharya,
  "Quantum FinOps: A Working Definition and Capability Map from Measured Bills," arXiv preprint,
  2026 (identifier forthcoming).
- If you reuse the data, please cite both the paper above and this dataset:
  D. Mahapatra, "Data for 'Quantum FinOps: A Working Definition and Capability Map from Measured Bills'
  [Data set]," GitHub, 2026, https://github.com/dmahapatra/quantum_runs_arxiv.
- The 250 jobs on ibm_fez, Garnet and Cepheus-1-108Q were run for D. Mahapatra, "Cost modeling and
  machine-learning based cost prediction for quantum cloud computing," Master's thesis, Metropolia
  University of Applied Sciences, 2026, https://urn.fi/URN:NBN:fi:amk-2026120135349.

## License

The paper and the original dataset and documentation in this repository are licensed under the
[Creative Commons Attribution 4.0 International License (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
You may share and adapt them, including commercially, provided you give appropriate credit, link to the
license, and indicate whether changes were made. See [LICENSE](LICENSE).

Please cite the paper and dataset as described above when using them. This license applies only to
material the authors have the rights to license; third-party materials and data subject to provider
terms are not covered. A separately published version of the paper may have different terms; consult
the publisher's terms for that version.
