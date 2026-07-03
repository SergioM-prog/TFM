# =============================================================================
# Stack de servicio definitivo (modelo + drift): backend privado + BFF público.
#
# Equivale a lo que antes desplegaban a mano deploy_backend.sh / deploy_frontend.sh
# / grant_bff_invoker.sh (Cloud Build + gcloud run deploy). Ahora es declarativo:
# deploy.sh construye las imágenes y pasa sus URIs (igual que el ETL), y Terraform
# crea los servicios, sus identidades y el permiso de invocación.
#
#   - tfm-backend : Cloud Run PRIVADO. Carga el champion del Vertex Model Registry
#                   y sirve inferencia/drift. Solo invocable por el SA del BFF.
#   - tfm-frontend: Cloud Run PÚBLICO (BFF). Sirve el SPA y proxea /api al backend
#                   privado inyectando un identity token.
#
# NOTA: estos servicios YA existen (creados por los scripts). Para adoptarlos sin
# recrearlos, hacer `terraform import` antes del primer apply (ver plan de migración).
# =============================================================================

# SAs dedicados (creados en 00_base), referenciados de forma determinista.
locals {
  tfm_backend_sa_email = "tfm-backend-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
  tfm_bff_sa_email     = "tfm-bff-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
}

# ---- Backend privado (modelo + drift) ----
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
  allow_unauthenticated = false # PRIVADO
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

# El backend lee el drift desde ml_monitoring (dataViewer scoped al dataset;
# el jobUser para ejecutar queries se concede a nivel de proyecto en 00_base).
resource "google_bigquery_dataset_iam_member" "backend_monitoring_viewer" {
  project    = var.project_id
  dataset_id = module.ml_monitoring.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${local.tfm_backend_sa_email}"
}

# ---- Frontend + BFF público ----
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
  allow_unauthenticated = true # PÚBLICO
  service_account       = local.tfm_bff_sa_email
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  env = {
    # Terraform resuelve la URL del backend automáticamente (el script la
    # buscaba con gcloud describe tras desplegar el backend).
    BACKEND_URL = module.backend_service.uri
  }
}

# ---- El BFF puede invocar el backend privado (equiv. grant_bff_invoker.sh) ----
resource "google_cloud_run_v2_service_iam_member" "bff_invokes_backend" {
  project  = var.project_id
  location = var.region
  name     = module.backend_service.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${local.tfm_bff_sa_email}"
}
