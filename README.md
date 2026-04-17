# AI Career Copilot

> Enterprise-grade AI-powered job search and career development SaaS platform.

## Quick Start

```bash
make .env && make dev && make migrate
```

Services: Frontend http://localhost:3000 · API http://localhost:8000 · Docs http://localhost:8000/docs

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, TypeScript, Tailwind, shadcn/ui, TanStack Query, Zustand |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic |
| Workers | Celery 5 + Redis |
| Database | PostgreSQL 16 |
| AI | OpenAI / Anthropic (pluggable abstraction) |
| Infra | Docker Compose (6 services) |

## API Endpoints

### Auth — `/api/v1/auth`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /register | — | Create account |
| POST | /login | — | Get token pair |
| POST | /refresh | — | Rotate refresh token |
| POST | /logout | ✓ | Revoke tokens |
| GET | /me | ✓ | Current user |

### Resumes — `/api/v1/resumes`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /upload | ✓ | Upload + AI parse (PDF/DOCX/TXT) |
| GET | / | ✓ | List resumes |
| GET | /{id} | ✓ | Detail with parsed data |

### Jobs — `/api/v1/jobs`
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | / | ✓ | Paginated list (q, location, level, type, remote, salary) |
| GET | /{id} | ✓ | Job detail |
| POST | /sync | ✓ | Sync from provider |

### Matches — `/api/v1/matches`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /run | ✓ | Score all jobs vs active resume |
| GET | / | ✓ | Ranked results |
| GET | /{id}/skill-gap | ✓ | AI learning roadmap (cached 1h) |

### Health
| GET | /health | — | Liveness |
| GET | /readiness | — | DB + Redis probe |

## Celery Tasks

| Task | Trigger |
|---|---|
| sync_jobs_task | Every 6h |
| run_match_for_user_task | After resume upload |
| dispatch_daily_digests_task | 08:00 UTC daily |
| send_digest_to_user_task | Per user fan-out |

## Developer Commands

```bash
make dev               # Start all (hot reload)
make down              # Stop all
make logs              # Tail logs
make migrate           # Run migrations
make migrate-create MSG="..."  # New migration
make test              # Run tests (requires Docker)
make lint              # ruff + mypy + eslint + tsc
make api-shell         # Shell into API
make db-shell          # psql
```

## Migrations

```
001 — users + audit_logs
002 — resumes (JSONB parsed_data)
003 — jobs (GIN index on skills_required)
004 — job_matches
```

## Phase Completion

- [x] Phase 1 — Monorepo, Docker, configs, AI prompts
- [x] Phase 2 — FastAPI core, DB, Redis, health endpoints
- [x] Phase 3 — Auth (JWT, bcrypt, refresh, denylist, audit)
- [x] Phase 4 — Resume upload, text extraction, AI parsing
- [x] Phase 5 — Job provider system, mock provider (60 jobs)
- [x] Phase 6 — AI match engine, skill gap, Redis cache
- [x] Phase 7 — Celery, daily digest email, background matching
- [x] Phase 8 — Frontend auth (login, register, Zustand)
- [x] Phase 9 — Dashboard UI (resume, jobs, matches, skill gap)
- [x] Phase 10 — Tests (116 passing), error pages, docs
