# =============================================================================
# Stack de servicio (prod) — ESTRUCTURA PREPARADA, sin desplegar todavía.
#
# Mismo diseño que dev/01_data/serving.tf: backend privado + BFF público con SAs
# dedicados. prod aún no está cableado del todo, así que faltan por añadir cuando
# se despliegue:
#   - Los SAs tfm-backend-prod / tfm-bff-prod en prod/00_base (con sus roles).
#   - El dataset ml_monitoring en prod y el binding dataViewer del backend
#     (ver dev/01_data/serving.tf: google_bigquery_dataset_iam_member).
# =============================================================================

locals {
  tfm_backend_sa_email = "tfm-backend-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
  tfm_bff_sa_email     = "tfm-bff-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
}

module "backend_service" {
  source                = "../../../modules/cloud_run_service"
  project_id            = var.project_id
  location              = var.region
  name                  = "tfm-backend"
  image                 = var.backend_image_uri
  container_port        = 8080
  cpu                   = "2"
  memory                = "2Gi"
  min_instances         = 0
  max_instances         = 2
  allow_unauthenticated = false
  service_account       = local.tfm_backend_sa_email
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  env = {
    GCP_PROJECT        = var.project_id
    GCP_REGION         = var.region
    MODEL_DISPLAY_NAME = "impago-credito-lgbm"
    ENV                = var.environment
  }
}

module "bff_service" {
  source                = "../../../modules/cloud_run_service"
  project_id            = var.project_id
  location              = var.region
  name                  = "tfm-frontend"
  image                 = var.bff_image_uri
  container_port        = 8080
  cpu                   = "1"
  memory                = "512Mi"
  min_instances         = 0
  max_instances         = 2
  allow_unauthenticated = true
  service_account       = local.tfm_bff_sa_email
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  env = {
    BACKEND_URL = module.backend_service.uri
  }
}

resource "google_cloud_run_v2_service_iam_member" "bff_invokes_backend" {
  project  = var.project_id
  location = var.region
  name     = module.backend_service.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${local.tfm_bff_sa_email}"
}
