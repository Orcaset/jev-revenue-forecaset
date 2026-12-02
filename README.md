# Revenue Forecast with Jev

This model builds a revenue forecast for 1,000 in-place clients using a bottoms-up approach. It queries Jev inline to determine contract renewal details from client history and CRM notes.

[Jev revenue forecast with Orcaset](https://github.com/user-attachments/assets/5d14b9f0-7531-429e-9717-cfd418cadeb8)

## Run the model

Requires an env var or `.env` file with a `TYPESAFE_API_KEY`.

```sh
uv sync
uv run main.py
```

`main.py` prints annual tables. `uv run report.py` prints revenue by cohort and churn by quarter as a Markdown table.

## How it Works

[`data/clients.json`](data/clients.json) holds simulated details for 1,000 clients. It includes first contract year, opening or current contract details, CRM notes, and the client's trailing twelve month usage growth.

Revenue is built out on a per-contract basis and rolled up into total revenue. At each contract roll date, Jev decides whether a client renews. If the client does renew, Jev also returns change in ACV using bucketed choices. If the client does not renew, Jev selects a reason for termination.

Forecasts for each contract are built as lazy [Orcaset](https://github.com/orcaset/orcaset-py) `Series`, so Jev decisions are fetched on-demand in response to end-user queries. All contracts ending in the same calendar year are sent to Jev together, the first time a query needs one of them.

In addition to typical cohort-based runoff tables, you can also do more novel things like grouping by termination cause by using Jev to categorize likely drivers.

## Perfomance

Total time to execute `main.py` has ranged from as little as 2.8 seconds to as much as 112 seconds. The range is presumably due to TypeSafe AI rate limiting some requests to manage demand.

## Output

Client contract-level forecasts in the following form.

```txt
Start                  2025-12-31  2026-12-31  2027-12-31
End                    2026-12-31  2027-12-31  2028-12-31
Marten Gaming revenue   18,100.00   20,338.17   27,150.00
```

By client cohort.

```txt
Start             2025-12-31     2026-12-31     2027-12-31
End               2026-12-31     2027-12-31     2028-12-31
  2015 cohort     371,923.21     363,862.37     363,400.00
  2016 cohort     497,347.02     529,393.44     496,930.00
  2017 cohort     692,111.63     646,614.89     581,655.54
  2018 cohort   2,366,199.42   2,520,961.45   2,417,954.60
  2019 cohort   2,296,304.97   2,524,498.75   2,564,462.26
  2020 cohort   2,754,193.93   2,864,893.46   2,768,034.85
  2021 cohort   4,298,762.93   4,501,875.10   4,374,897.19
  2022 cohort   4,984,152.47   5,066,250.92   4,926,372.12
  2023 cohort   7,990,522.26   8,451,033.62   7,981,048.18
  2024 cohort   7,007,596.38   8,154,210.41   8,173,141.62
  2025 cohort   6,780,856.74   8,163,269.67   8,132,559.34
  2026 cohort   5,210,371.56  10,323,039.64   9,954,567.35
----------------------------------------------------------
Total revenue  45,250,342.53  54,109,903.73  52,735,023.04
```

Cumulative dollar churn by termination reason.

```txt
Start                            2025-12-31    2026-12-31    2027-12-31
End                              2026-12-31    2027-12-31    2028-12-31
  budget_cut                   1,086,300.00  2,591,100.00  3,435,400.00
  lost_champion                  613,500.00  1,369,200.00  1,687,900.00
  competitor                     400,300.00    907,800.00  1,181,000.00
  low_adoption                   104,700.00    570,600.00  1,163,700.00
  unclear                        409,300.00    677,200.00    761,300.00
-----------------------------------------------------------------------
Total cumulative lost revenue  2,614,100.00  6,115,900.00  8,229,300.00
```
