output "table_id" {
  description = "ID of the created table."
  value       = google_bigquery_table.bq_table.table_id
}
