# ---- Frontend Cloud Run Service (public SPA) ----

module "frontend_service" {
  source                = "../../../modules/cloud_run_service"
  project_id            = var.project_id
  location              = var.region
  name                  = "frontend-${var.environment}"
  image                 = var.frontend_image_uri
  container_port        = 80
  cpu                   = "1"
  memory                = "512Mi"
  min_instances         = 0
  max_instances         = 2
  allow_unauthenticated = true
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  # Injected into env-config.js at container startup so the SPA calls the API
  # and initialises Firebase Auth.
  env = {
    API_BASE_URL         = module.api_service.uri
    FIREBASE_API_KEY     = data.google_firebase_web_app_config.panel.api_key
    FIREBASE_AUTH_DOMAIN = data.google_firebase_web_app_config.panel.auth_domain
    FIREBASE_PROJECT_ID  = var.project_id
  }
}
