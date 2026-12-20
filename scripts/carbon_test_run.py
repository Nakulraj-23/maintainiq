"""Measure the energy and emissions of one run of the backend pytest suite with CodeCarbon.

Usage (from the repo root, with the project virtualenv active):
    python scripts/carbon_test_run.py

Uses OfflineEmissionsTracker (no network calls; country_iso_code="IND" so the Indian grid
average is used). Writes docs/results/emissions.csv (CodeCarbon's own log) and
docs/results/carbon_test_run.md. Tests run against the separate maintainiq_test database.
"""
import os
import platform
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from codecarbon import OfflineEmissionsTracker

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "results"
OUT.mkdir(parents=True, exist_ok=True)

CMD = [sys.executable, "-m", "pytest", "-q"]
env = dict(os.environ,
           DATABASE_URL="postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq_test",
           EMBEDDER="hashing", LLM_PROVIDERS="offline")

tracker = OfflineEmissionsTracker(country_iso_code="IND", output_dir=str(OUT), project_name="maintainiq-tests",
                                  measure_power_secs=5, log_level="error")
tracker.start()
proc = subprocess.run(CMD, cwd=ROOT / "backend", env=env, capture_output=True, text=True)
emissions_kg = tracker.stop()
d = tracker.final_emissions_data

summary = next((ln for ln in reversed(proc.stdout.strip().splitlines()) if re.search(r"\d+ (passed|failed)", ln)),
               "(no pytest summary line found)")
cpu_model = getattr(d, "cpu_model", None)
md = f"""# CodeCarbon test run: pytest suite

Measured with CodeCarbon `OfflineEmissionsTracker` around one run of the backend test suite.

| Item | Value |
|---|---|
| Date | {datetime.now().strftime('%Y-%m-%d')} |
| pytest result | {summary} |
| Duration | {d.duration:.1f} s |
| Energy consumed | {d.energy_consumed:.6f} kWh |
| Emissions | {emissions_kg:.6f} kg CO2eq |
| Grid assumption | country_iso_code="IND" (CodeCarbon's built-in national average carbon intensity) |
| Machine | Cloud Linux container, 2 CPUs ({platform.platform()}; CPU reported by CodeCarbon: {cpu_model}) |
| CodeCarbon version | {__import__('codecarbon').__version__} |

## Exact command

```
cd {ROOT} && python scripts/carbon_test_run.py
# which runs, inside the tracker:  cd backend && DATABASE_URL=postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq_test EMBEDDER=hashing LLM_PROVIDERS=offline python -m pytest -q
```

Raw log: `docs/results/emissions.csv` (project_name `maintainiq-tests`).

## How to read this

- This is one run on a cloud container, not the team's laptop. Tracking mode: {d.tracking_mode}; CodeCarbon modelled
  CPU power at {d.cpu_power:.2f} W and RAM power at {d.ram_power:.1f} W (modelled, not read from a power meter; RAM
  accounts for most of the energy). Treat the numbers as estimates.
- The team will re-run the same script on the Mac and record that result separately: [MAC RE-RUN: energy, emissions, date].
- A single short run is not a trend. The carbon log (kept by the Scrum Master) should collect one entry per sprint.
"""
(OUT / "carbon_test_run.md").write_text(md)
print(md)
sys.exit(proc.returncode)
