# CodeCarbon test run: pytest suite

Measured with CodeCarbon `OfflineEmissionsTracker` around one run of the backend test suite.

| Item | Value |
|---|---|
| Date | 2026-12-20 |
| pytest result | 1 failed, 21 passed in 15.71s |
| Duration | 17.2 s |
| Energy consumed | 0.000071 kWh |
| Emissions | 0.000048 kg CO2eq |
| Grid assumption | country_iso_code="IND" (CodeCarbon's built-in national average carbon intensity) |
| Machine | Cloud Linux container, 2 CPUs (Linux-6.18.44-fc-v3140-x86_64-with-glibc2.39; CPU reported by CodeCarbon: Intel(R) Xeon(R) Processor @ 2.30GHz) |
| CodeCarbon version | 3.3.3 |

## Exact command

```
cd /home/claude/maintainiq && python scripts/carbon_test_run.py
# which runs, inside the tracker:  cd backend && DATABASE_URL=postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq_test EMBEDDER=hashing LLM_PROVIDERS=offline python -m pytest -q
```

Raw log: `docs/results/emissions.csv` (project_name `maintainiq-tests`).

## How to read this

- This is one run on a shared cloud container, not the team's laptop. Cloud CPU power is estimated by CodeCarbon
  (it could not read hardware power counters here unless the CSV says otherwise), so treat it as an estimate.
- The team will re-run the same script on the Mac and record that result separately: [MAC RE-RUN: energy, emissions, date].
- A single short run is not a trend. The carbon log (kept by the Scrum Master) should collect one entry per sprint.
