# Data

- `MetroPT3(AirCompressor).csv` (not in git, ~200 MB): MetroPT-3, UCI dataset 791,
  licence CC BY 4.0. Download from https://archive.ics.uci.edu/dataset/791/metropt+3+dataset
  and place it here. Without it the app uses the synthetic fixture below.
- `metropt3_failures.json`: the four air-leak failure reports from the dataset's
  official description (all verified against `Data Description_Metro.pdf`).
- `fixture_metropt_like.csv` (generated, not in git): SYNTHETIC data with the same
  columns, made by `python -m app.data.fixture`. Used for tests. Never report results
  from it as real.
