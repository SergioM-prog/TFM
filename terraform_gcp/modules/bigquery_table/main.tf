resource "google_bigquery_table" "bq_table" {
  project             = var.project_id
  dataset_id          = var.dataset_id
  table_id            = var.table_id
  description         = var.description
  deletion_protection = var.deletion_protection
  schema              = file("${path.root}/schemas/${var.schema_file}")
  labels              = var.labels
}
