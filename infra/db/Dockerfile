# PostGIS for dev/prod compose (owner item 4). The upstream tag still ships OS packages with
# known CRITICAL/HIGH fixes available (e.g. brotli CVE-2026-111497 on 2026-12-08), so this image
# applies the Alpine security updates on top of the digest-pinned base. Rebuild to pick up new fixes.
# Used by the dev, prod and test compose files. The GitHub Actions service container cannot build,
# so CI's throwaway test DB runs the base digest (synthetic data only; not a deployed image).
FROM postgis/postgis:16-3.5-alpine@sha256:47e961a569fd52ff31f0fe205ed91eeab17d9f5fff6722e6d7ea6b588748b293
RUN apk upgrade --no-cache
