# PostGIS for dev/prod compose. The upstream tag still ships OS packages with
# known CRITICAL/HIGH fixes available (e.g. brotli CVE-2026-111497 on 2026-12-08), so this image
# applies the Alpine security updates on top of the digest-pinned base. Rebuild to pick up new fixes.
# Used by the dev, prod and test compose files. The GitHub Actions service container cannot build,
# so CI's throwaway test DB runs the base digest (synthetic data only; not a deployed image).
FROM postgis/postgis:18-3.6-alpine@sha256:c53a483fc274072dfa02cd491efa79f3c8ae0a10774a0ece6c9c53b6a632cdef
RUN apk upgrade --no-cache
