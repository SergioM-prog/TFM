# ---- Eventarc: GCS upload -> API /events ----

data "google_project" "current" {
  project_id = var.project_id
}

# Cloud Storage events are delivered through Pub/Sub: the GCS service agent must
# be allowed to publish.
resource "google_project_iam_member" "gcs_pubsub_publisher" {
  project = var.project_id
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:service-${data.google_project.current.number}@gs-project-accounts.iam.gserviceaccount.com"
}

# Identity Eventarc uses to deliver events and invoke the API service.
resource "google_project_iam_member" "api_event_receiver" {
  project = var.project_id
  role    = "roles/eventarc.eventReceiver"
  member  = "serviceAccount:${local.api_sa_email}"
}

resource "google_cloud_run_v2_service_iam_member" "api_eventarc_invoker" {
  project  = var.project_id
  location = var.region
  name     = module.api_service.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${local.api_sa_email}"
}

# Fire the API's /events endpoint whenever an object is finalized in the raw
# bucket. The prefix (inbound/<model>/) is filtered inside the handler, since
# storage triggers only filter by bucket.
resource "google_eventarc_trigger" "inbound_upload" {
  name     = "inbound-upload-${var.environment}"
  project  = var.project_id
  location = var.region
  labels   = local.common_label

  matching_criteria {
    attribute = "type"
    value     = "google.cloud.storage.object.v1.finalized"
  }
  matching_criteria {
    attribute = "bucket"
    value     = local.raw_bucket_name
  }

  destination {
    cloud_run_service {
      service = module.api_service.name
      region  = var.region
      path    = "/events"
    }
  }

  service_account = local.api_sa_email

  depends_on = [
    google_project_iam_member.gcs_pubsub_publisher,
    google_project_iam_member.api_event_receiver,
    google_cloud_run_v2_service_iam_member.api_eventarc_invoker,
  ]
}
