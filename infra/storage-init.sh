#!/bin/sh
# One-shot MinIO setup (M02-S5 bucket; M02 foundation closure: scoped identities, owner item 3).
# Creates the products bucket and two non-root identities:
#   tiler  - s3:GetObject on bso-products/jobs/* only: no list, upload, overwrite or delete.
#   worker - put/get on bso-products/jobs/* (attempt-scoped outputs); no delete, no other bucket.
# The API holds no storage credential it uses. Idempotent: safe to re-run; re-running resets the
# passwords and policies to the values given here.
set -eu
: "${MINIO_ROOT_USER:?}" "${MINIO_ROOT_PASSWORD:?}"
: "${TILER_S3_ACCESS_KEY:?}" "${TILER_S3_SECRET_KEY:?}" "${WORKER_S3_ACCESS_KEY:?}" "${WORKER_S3_SECRET_KEY:?}"
B=bso-products
mc alias set local http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
mc mb --ignore-existing "local/$B"
mc anonymous set none "local/$B" >/dev/null
# Versioning: even a raw overwrite with the worker key (the S3 policy cannot forbid one) keeps the
# original version; the worker itself uploads with If-None-Match and never replaces a key.
mc version enable "local/$B" >/dev/null

p=$(mktemp -d)
cat > "$p/tiler.json" <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":["s3:GetObject"],"Resource":["arn:aws:s3:::$B/jobs/*"]}]}
JSON
cat > "$p/worker.json" <<JSON
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["s3:PutObject","s3:GetObject","s3:AbortMultipartUpload","s3:ListMultipartUploadParts"],
  "Resource":["arn:aws:s3:::$B/jobs/*"]}]}
JSON
mc admin policy create local bso-tiler-read "$p/tiler.json" >/dev/null
mc admin policy create local bso-worker-publish "$p/worker.json" >/dev/null
mc admin user add local "$TILER_S3_ACCESS_KEY" "$TILER_S3_SECRET_KEY" >/dev/null
mc admin user add local "$WORKER_S3_ACCESS_KEY" "$WORKER_S3_SECRET_KEY" >/dev/null
# attach fails if already attached; the policy content above was just replaced either way
mc admin policy attach local bso-tiler-read --user "$TILER_S3_ACCESS_KEY" >/dev/null 2>&1 || true
mc admin policy attach local bso-worker-publish --user "$WORKER_S3_ACCESS_KEY" >/dev/null 2>&1 || true
# the image has no grep: verify each attachment with a shell pattern, failing closed
case "$(mc admin policy entities local --user "$TILER_S3_ACCESS_KEY")" in *bso-tiler-read*) ;; *) echo "tiler policy not attached" >&2; exit 1;; esac
case "$(mc admin policy entities local --user "$WORKER_S3_ACCESS_KEY")" in *bso-worker-publish*) ;; *) echo "worker policy not attached" >&2; exit 1;; esac
rm -rf "$p"
echo "storage-init: bucket $B, tiler (read-only) and worker (publish) identities ready"
