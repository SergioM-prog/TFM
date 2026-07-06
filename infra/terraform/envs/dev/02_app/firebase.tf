# ---- Firebase Auth (Identity Platform) + Web App ----
# Email/password is always enabled. Google sign-in is enabled only when an OAuth
# client id is supplied (var.google_signin_client_id). The Web App is registered
# so its browser config (api_key, auth_domain) can be injected into the SPA,
# removing any manual key handling. identitytoolkit/firebase APIs are enabled in
# 00_base.

resource "google_identity_platform_config" "default" {
  project = var.project_id

  sign_in {
    allow_duplicate_emails = false

    email {
      enabled           = true
      password_required = true
    }
  }
}

resource "google_identity_platform_default_supported_idp_config" "google" {
  count         = var.google_signin_client_id == "" ? 0 : 1
  project       = var.project_id
  idp_id        = "google.com"
  client_id     = var.google_signin_client_id
  client_secret = var.google_signin_client_secret
  enabled       = true

  depends_on = [google_identity_platform_config.default]
}

# Make the GCP project a Firebase project and register a Web App, so the browser
# config is available as Terraform outputs (no manual Web API key needed).
resource "google_firebase_project" "default" {
  provider = google-beta
  project  = var.project_id
}

resource "google_firebase_web_app" "panel" {
  provider     = google-beta
  project      = var.project_id
  display_name = "TFM MLOps panel (${var.environment})"

  depends_on = [google_firebase_project.default]
}

data "google_firebase_web_app_config" "panel" {
  provider   = google-beta
  project    = var.project_id
  web_app_id = google_firebase_web_app.panel.app_id
}
