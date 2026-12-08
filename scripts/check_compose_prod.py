#!/usr/bin/env python3
"""M02-S2B: render the merged production compose config and check that it fails closed.

Uses generated throwaway values (never real secrets) and only runs `docker compose config`,
so nothing starts. Exit 1 on any finding.
"""
import json
import os
import secrets
import subprocess
import sys

FILES = ["-f", "infra/docker-compose.yml", "-f", "infra/docker-compose.prod.yml"]
DEV_VALUES = ("bso_dev", "change-me", "test-only", "localhost")
REQUIRED = ["POSTGRES_PASSWORD", "JWT_SECRET", "WORKER_S3_ACCESS_KEY", "WORKER_S3_SECRET_KEY",
            "TILER_S3_ACCESS_KEY", "TILER_S3_SECRET_KEY", "MINIO_ROOT_USER",
            "MINIO_ROOT_PASSWORD", "DATABASE_URL", "WORKER_DATABASE_URL",
            "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "PUBLIC_BASE_URL"]


def render(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items() if k not in REQUIRED}
    return subprocess.run(["docker", "compose", *FILES, "--profile", "storage", "--profile", "tiler",
                           "config", "--format", "json"], env={**clean, **env}, capture_output=True, text=True)


def main() -> int:
    errors: list[str] = []
    if render({}).returncode == 0:
        errors.append("prod config renders without secrets; every secret must be ${VAR:?}")
    env = {k: secrets.token_urlsafe(24) for k in REQUIRED}
    env["DATABASE_URL"] = f"postgresql+asyncpg://bso:{env['POSTGRES_PASSWORD']}@db:5432/bso"
    env["WORKER_DATABASE_URL"] = f"postgresql://bso:{env['POSTGRES_PASSWORD']}@db:5432/bso"
    env["OIDC_ISSUER"], env["PUBLIC_BASE_URL"] = "https://tenant.example.auth0.com/", "https://bso.example"
    r = render(env)
    if r.returncode != 0:
        print(r.stderr, file=sys.stderr)
        return 1
    cfg = json.loads(r.stdout)
    if cfg.get("name") != "bso-prod":
        errors.append(f"project name {cfg.get('name')!r}: production must not share the dev project")
    for name, svc in cfg["services"].items():
        for key, value in (svc.get("environment") or {}).items():
            if any(d in str(value) for d in DEV_VALUES):
                errors.append(f"{name}.{key} keeps a development value")
        ports = svc.get("ports") or []
        if name != "api" and ports:
            errors.append(f"{name} publishes ports {ports}")
        if name == "api" and any(p.get("host_ip") != "127.0.0.1" for p in ports):
            errors.append("api is published beyond 127.0.0.1")
        if name in ("api", "worker", "migrate"):
            if (svc.get("environment") or {}).get("BSO_ENV") != "production":
                errors.append(f"{name}: BSO_ENV is not production")
            if not svc.get("read_only"):
                errors.append(f"{name}: root filesystem is writable")
            if "ALL" not in (svc.get("cap_drop") or []):
                errors.append(f"{name}: capabilities not dropped")
    # Owner item 3: tiler read-only root with a bounded tmpfs; tiler and worker hold different keys.
    tiler, worker = cfg["services"]["tiler"], cfg["services"]["worker"]
    if not tiler.get("read_only") or not any("size=" in str(t) for t in (tiler.get("tmpfs") or [])):
        errors.append("tiler: root filesystem is writable or its tmpfs is unbounded")
    if (tiler.get("environment") or {}).get("AWS_ACCESS_KEY_ID") == (worker.get("environment") or {}).get("S3_ACCESS_KEY"):
        errors.append("tiler and worker share a storage identity")
    # M02-S4: the tiler sits only on internal networks (no egress) and the API can reach it.
    tiler_nets = set((cfg["services"]["tiler"].get("networks") or {}).keys())
    nets = cfg.get("networks") or {}
    if not tiler_nets or any(not (nets.get(n) or {}).get("internal") for n in tiler_nets):
        errors.append(f"tiler: networks {sorted(tiler_nets)} are not all internal (egress)")
    if not tiler_nets & set((cfg["services"]["api"].get("networks") or {}).keys()):
        errors.append("tiler: the api shares no network with it")
    if not str((cfg["services"]["api"].get("environment") or {}).get("TILER_URL", "")).startswith("http://tiler"):
        errors.append("api: TILER_URL does not name the internal tiler")
    api_env = cfg["services"]["api"].get("environment") or {}
    if api_env.get("DEV_AUTH_ENABLED") != "false":
        errors.append("api: DEV_AUTH_ENABLED is not false")
    # M01-S4: session cookies only over https.
    if api_env.get("SESSION_COOKIE_SECURE") != "true" or not str(api_env.get("PUBLIC_BASE_URL", "")).startswith("https://"):
        errors.append("api: SESSION_COOKIE_SECURE/PUBLIC_BASE_URL allow cookies over plain http")
    for e in errors:
        print(f"compose-prod: FAIL {e}")
    if not errors:
        print(f"compose-prod: ok ({len(cfg['services'])} services)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
