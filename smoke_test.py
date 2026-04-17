#!/usr/bin/env python3
"""
smoke_test.py — End-to-end smoke test for a running AI Career Copilot stack.

Validates the full happy path against a live API:
    1. Health + readiness
    2. Register a new user
    3. Login and get tokens
    4. Access protected /me endpoint
    5. Sync jobs from mock provider
    6. List jobs (verify data)
    7. Logout

Run against local dev stack:
    python smoke_test.py

Run against a specific URL:
    API_URL=https://api.myapp.com python smoke_test.py

Requirements: httpx (pip install httpx)
"""

from __future__ import annotations

import os
import sys
import time
import uuid

try:
    import httpx
except ImportError:
    print("ERROR: httpx not installed. Run: pip install httpx")
    sys.exit(1)

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
TIMEOUT = 30.0

# Generate unique test credentials so this script is idempotent
_uid = str(uuid.uuid4())[:8]
TEST_EMAIL = f"smoke_{_uid}@test.example.com"
TEST_PASSWORD = "SmokeTest123"
TEST_NAME = f"Smoke Tester {_uid}"


def _ok(label: str, condition: bool, detail: str = "") -> None:
    status = "✓" if condition else "✗"
    suffix = f"  ({detail})" if detail else ""
    print(f"  {status}  {label}{suffix}")
    if not condition:
        print(f"\nSMOKE TEST FAILED at: {label}")
        sys.exit(1)


def run() -> None:
    print(f"\nAI Career Copilot — Smoke Test")
    print(f"Target: {API_URL}")
    print("-" * 50)

    with httpx.Client(base_url=API_URL, timeout=TIMEOUT) as client:

        # ── 1. Health ─────────────────────────────────────────────
        print("\n[1] Health probes")
        r = client.get("/health")
        _ok("GET /health returns 200", r.status_code == 200)
        _ok("status=ok", r.json().get("status") == "ok")
        _ok("X-Correlation-ID header present", "x-correlation-id" in r.headers)

        r = client.get("/readiness")
        _ok("GET /readiness returns 200", r.status_code == 200)
        body = r.json()
        _ok("readiness has dependencies", "dependencies" in body)
        _ok("postgres key present", "postgres" in body["dependencies"])
        _ok("redis key present", "redis" in body["dependencies"])
        dep_status = body.get("status", "")
        _ok(f"stack status is ready/degraded (got: {dep_status})",
            dep_status in ("ready", "degraded"))

        # ── 2. Register ───────────────────────────────────────────
        print("\n[2] Auth — Register")
        r = client.post("/api/v1/auth/register", json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "full_name": TEST_NAME,
        })
        _ok("POST /register returns 201", r.status_code == 201,
            f"got {r.status_code}: {r.text[:200]}")
        data = r.json()
        _ok("response has tokens", "tokens" in data)
        _ok("response has user", "user" in data)
        _ok("access_token present", bool(data["tokens"].get("access_token")))
        _ok("refresh_token present", bool(data["tokens"].get("refresh_token")))
        _ok("user.email matches", data["user"]["email"] == TEST_EMAIL)
        _ok("hashed_password NOT in response", "hashed_password" not in data["user"])

        access_token = data["tokens"]["access_token"]
        refresh_token = data["tokens"]["refresh_token"]

        # ── 3. Duplicate register → 409 ───────────────────────────
        print("\n[3] Auth — Duplicate registration rejected")
        r = client.post("/api/v1/auth/register", json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        })
        _ok("duplicate register returns 409", r.status_code == 409)
        _ok("error code correct", r.json().get("error") == "EMAIL_ALREADY_REGISTERED")

        # ── 4. Login ──────────────────────────────────────────────
        print("\n[4] Auth — Login")
        r = client.post("/api/v1/auth/login", json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        })
        _ok("POST /login returns 200", r.status_code == 200)
        login_data = r.json()
        _ok("login tokens present", "tokens" in login_data)
        access_token = login_data["tokens"]["access_token"]

        # ── 5. Bad password → 401 ─────────────────────────────────
        print("\n[5] Auth — Bad credentials rejected")
        r = client.post("/api/v1/auth/login", json={
            "email": TEST_EMAIL,
            "password": "WrongPass999",
        })
        _ok("wrong password returns 401", r.status_code == 401)

        # ── 6. Protected /me ──────────────────────────────────────
        print("\n[6] Auth — Protected endpoint")
        headers = {"Authorization": f"Bearer {access_token}"}

        r = client.get("/api/v1/auth/me", headers=headers)
        _ok("GET /me returns 200", r.status_code == 200)
        _ok("me.email correct", r.json()["email"] == TEST_EMAIL)

        r = client.get("/api/v1/auth/me")
        _ok("GET /me without token returns 401", r.status_code == 401)

        r = client.get("/api/v1/auth/me",
                       headers={"Authorization": "Bearer not.a.real.jwt"})
        _ok("GET /me with bad token returns 401", r.status_code == 401)

        # ── 7. Rate limit headers ─────────────────────────────────
        print("\n[7] Rate limiting headers")
        r = client.get("/api/v1/auth/me", headers=headers)
        _ok("X-RateLimit-Limit header present",
            "x-ratelimit-limit" in r.headers)
        _ok("X-RateLimit-Remaining header present",
            "x-ratelimit-remaining" in r.headers)

        # ── 8. Jobs sync ──────────────────────────────────────────
        print("\n[8] Jobs — Sync from mock provider")
        r = client.post("/api/v1/jobs/sync?provider=mock&limit=60", headers=headers)
        _ok("POST /jobs/sync returns 200", r.status_code == 200,
            f"got {r.status_code}: {r.text[:200]}")
        sync = r.json()
        _ok("total_fetched is 60", sync.get("total_fetched") == 60,
            f"got {sync.get('total_fetched')}")
        _ok("provider is mock", sync.get("provider") == "mock")
        total_upserted = sync.get("created", 0) + sync.get("updated", 0)
        _ok("created+updated = 60", total_upserted == 60,
            f"got created={sync.get('created')} updated={sync.get('updated')}")

        # ── 9. Jobs list ──────────────────────────────────────────
        print("\n[9] Jobs — List and filter")
        r = client.get("/api/v1/jobs?page_size=10", headers=headers)
        _ok("GET /jobs returns 200", r.status_code == 200)
        jobs_data = r.json()
        _ok("jobs total >= 60", jobs_data.get("total", 0) >= 60,
            f"got {jobs_data.get('total')}")
        _ok("items list non-empty", len(jobs_data.get("items", [])) > 0)
        job = jobs_data["items"][0]
        _ok("job has required fields",
            all(f in job for f in ["id", "title", "company", "skills_required"]))

        # Filter by remote
        r = client.get("/api/v1/jobs?is_remote=true", headers=headers)
        _ok("remote filter returns 200", r.status_code == 200)
        remote_jobs = r.json()
        _ok("remote jobs all have is_remote=true",
            all(j["is_remote"] for j in remote_jobs.get("items", [])))

        # Single job detail
        job_id = job["id"]
        r = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
        _ok("GET /jobs/{id} returns 200", r.status_code == 200)
        _ok("job id matches", r.json()["id"] == job_id)

        # ── 10. Matches list (empty — no resume yet) ──────────────
        print("\n[10] Matches — List (empty)")
        r = client.get("/api/v1/matches", headers=headers)
        _ok("GET /matches returns 200", r.status_code == 200)
        matches = r.json()
        _ok("matches has items key", "items" in matches)
        # No resume uploaded, so total should be 0
        _ok("no matches yet (no resume)", matches.get("total", 0) == 0,
            f"got {matches.get('total')}")

        # ── 11. Refresh token ─────────────────────────────────────
        print("\n[11] Auth — Token refresh")
        r = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        _ok("POST /refresh returns 200", r.status_code == 200)
        new_tokens = r.json()
        _ok("new access_token issued", bool(new_tokens.get("access_token")))
        _ok("new refresh_token issued", bool(new_tokens.get("refresh_token")))
        # Old refresh token should be invalid now (rotated)
        r = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        _ok("old refresh token rejected after rotation", r.status_code == 401)

        # ── 12. Logout ────────────────────────────────────────────
        print("\n[12] Auth — Logout")
        new_access = new_tokens["access_token"]
        new_refresh = new_tokens["refresh_token"]
        r = client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {new_access}"},
            json={"refresh_token": new_refresh},
        )
        _ok("POST /logout returns 200", r.status_code == 200)
        _ok("logout message present", "message" in r.json())

        # Access token should now be denylisted
        r = client.get("/api/v1/auth/me",
                       headers={"Authorization": f"Bearer {new_access}"})
        _ok("denylisted token rejected", r.status_code == 401)

    print()
    print("=" * 50)
    print("  ALL SMOKE TESTS PASSED ✓")
    print("=" * 50)
    print()


if __name__ == "__main__":
    t0 = time.monotonic()
    run()
    print(f"  Completed in {time.monotonic() - t0:.2f}s\n")
