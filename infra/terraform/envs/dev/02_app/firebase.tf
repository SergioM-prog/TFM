# ---- Firebase Auth (Identity Platform) ----
# Email/password is always enabled. Google sign-in is enabled only when an OAuth
# client id is supplied (var.google_signin_client_id). identitytoolkit API is
# enabled in 00_base.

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
