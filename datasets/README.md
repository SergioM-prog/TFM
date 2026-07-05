# datasets/ — unified raw data (source of truth)

One subfolder per theme. The deployment (`./deploy.sh` / `.\deploy.ps1`) uploads
these raw CSVs to the GCS raw-data bucket, where the ETL Cloud Run Jobs read them
and load the model-ready tables into BigQuery.

| Theme | Folder | Raw file(s) | In git? |
|---|---|---|---|
| Premier League (football) | `premier_league/` | `20*.csv`, `EPLStandings.csv` | yes |
| Impago de crédito | `impago_credito/` | `df_completo_cr.csv` (~1.1 GB), `ExplicacionVariables.csv` | only the dictionary |
| Telco churn | `telco_churn/` | `WA_Fn-UseC_-Telco-Customer-Churn.csv` | yes |
| PaySim fraud | `paysim_fraud/` | `paysim_clean_initial.csv` (~470 MB) | no |

Large files (`df_completo_cr.csv`, `paysim_clean_initial.csv`) are gitignored;
the pipelines skip them without failing when absent.
