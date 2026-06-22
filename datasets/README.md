# datasets/ — unified raw data (source of truth)

One subfolder per theme. Both local mode (`docker compose up` → Postgres) and
cloud mode (`./deploy.sh` → BigQuery) read raw CSVs from here.

| Theme | Folder | Raw file(s) | In git? |
|---|---|---|---|
| Premier League (football) | `premier_league/` | `20*.csv`, `EPLStandings.csv` | yes |
| Impago de crédito | `impago_credito/` | `df_completo_cr.csv` (~1.1 GB), `ExplicacionVariables.csv` | only the dictionary |
| Telco churn | `telco_churn/` | `WA_Fn-UseC_-Telco-Customer-Churn.csv` | yes |
| PaySim fraud | `paysim_fraud/` | `paysim_clean_initial.csv` (~470 MB) | no |

Large files (`df_completo_cr.csv`, `paysim_clean_initial.csv`) are gitignored;
the pipelines skip them without failing when absent.
