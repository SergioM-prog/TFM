# Deployer toolbox image. Bundles everything deploy/run.sh needs — gcloud,
# gsutil, terraform and python with the Vertex pipeline launch deps — so the
# host only needs Docker. The repo is mounted at /workspace at run time, so this
# image carries tools only and its build context stays tiny (the deploy/ dir).
FROM google/cloud-sdk:slim

ARG TERRAFORM_VERSION=1.9.8

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip git unzip curl ca-certificates \
 && ARCH="$(dpkg --print-architecture)" \
 && curl -fsSL "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_${ARCH}.zip" -o /tmp/terraform.zip \
 && unzip -o /tmp/terraform.zip -d /usr/local/bin \
 && rm /tmp/terraform.zip \
 && rm -rf /var/lib/apt/lists/*

# Deps to compile and submit the Vertex training pipeline (mlops/requirements.txt).
# The pipeline components install their own heavy libs at run time in Vertex, so
# only kfp and the GCP clients are needed here.
RUN pip3 install --no-cache-dir --break-system-packages \
      "kfp>=2.7,<3.0" \
      "google-cloud-aiplatform>=1.60,<2.0" \
      "google-cloud-bigquery>=3.20,<4.0" \
      "google-cloud-storage>=2.16,<3.0"

WORKDIR /workspace
