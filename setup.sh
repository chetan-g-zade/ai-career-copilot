#!/usr/bin/env bash
# =============================================================================
# setup.sh — AI Career Copilot developer bootstrap script
#
# Run once after cloning:
#   chmod +x setup.sh && ./setup.sh
#
# What it does:
#   1. Checks tool prerequisites (docker, make, python, node)
#   2. Creates .env from .env.example if missing
#   3. Validates required environment variables are set
#   4. Starts Docker services
#   5. Runs database migrations
#   6. Syncs mock job data
#   7. Prints next steps
# =============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color
BOLD='\033[1m'

ok()   { echo -e "  ${GREEN}✓${NC}  $1"; }
warn() { echo -e "  ${YELLOW}⚠${NC}  $1"; }
err()  { echo -e "  ${RED}✗${NC}  $1"; }
info() { echo -e "  ${BLUE}→${NC}  $1"; }
section() { echo -e "\n${BOLD}$1${NC}"; }

echo ""
echo -e "${BOLD}AI Career Copilot — Developer Setup${NC}"
echo "======================================"

# =============================================================================
# 1. Prerequisites
# =============================================================================
section "[1/6] Checking prerequisites..."

MISSING=0

check_tool() {
    local tool=$1
    local min_version=$2
    if command -v "$tool" &>/dev/null; then
        ok "$tool found ($(command -v "$tool"))"
    else
        err "$tool not found — please install it"
        MISSING=$((MISSING + 1))
    fi
}

check_tool docker
check_tool make
check_tool python3
check_tool node

# Check docker daemon is running
if docker info &>/dev/null 2>&1; then
    ok "Docker daemon is running"
else
    err "Docker daemon is not running — start Docker Desktop or dockerd"
    MISSING=$((MISSING + 1))
fi

if [ $MISSING -gt 0 ]; then
    echo ""
    err "Missing $MISSING prerequisite(s). Please install them and re-run."
    exit 1
fi

# =============================================================================
# 2. Environment file
# =============================================================================
section "[2/6] Environment configuration..."

if [ ! -f ".env" ]; then
    info "Creating .env from .env.example..."
    cp .env.example .env
    ok ".env created"
    warn "Open .env and add your AI provider API key before starting"
else
    ok ".env already exists"
fi

# Check for required secrets
AI_KEY_SET=0
if grep -q "^OPENAI_API_KEY=sk-" .env 2>/dev/null; then
    ok "OPENAI_API_KEY is configured"
    AI_KEY_SET=1
fi
if grep -q "^ANTHROPIC_API_KEY=sk-ant-" .env 2>/dev/null; then
    ok "ANTHROPIC_API_KEY is configured"
    AI_KEY_SET=1
fi
if [ $AI_KEY_SET -eq 0 ]; then
    warn "No AI API key configured in .env"
    warn "Set OPENAI_API_KEY or ANTHROPIC_API_KEY to enable AI features"
    warn "The app will start but resume parsing and matching will fail"
fi

SECRET_KEY=$(grep "^SECRET_KEY=" .env 2>/dev/null | cut -d= -f2)
if [ "$SECRET_KEY" = "change_me_to_a_64char_random_hex_string" ] || [ -z "$SECRET_KEY" ]; then
    warn "SECRET_KEY is using the default value — generating a secure one..."
    NEW_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s|^SECRET_KEY=.*|SECRET_KEY=$NEW_SECRET|" .env
    else
        sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$NEW_SECRET|" .env
    fi
    ok "SECRET_KEY generated and saved to .env"
fi

# =============================================================================
# 3. Build images
# =============================================================================
section "[3/6] Building Docker images..."
info "This may take a few minutes on first run..."
docker compose -f docker-compose.yml -f docker-compose.override.yml build --quiet
ok "Images built"

# =============================================================================
# 4. Start services
# =============================================================================
section "[4/6] Starting services..."
docker compose -f docker-compose.yml -f docker-compose.override.yml up -d
ok "Services started"

info "Waiting for PostgreSQL to be ready..."
for i in $(seq 1 30); do
    if docker compose exec -T postgres pg_isready -q 2>/dev/null; then
        ok "PostgreSQL is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        err "PostgreSQL did not become ready in 30s"
        docker compose logs postgres | tail -20
        exit 1
    fi
    sleep 1
done

info "Waiting for Redis to be ready..."
for i in $(seq 1 15); do
    if docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; then
        ok "Redis is ready"
        break
    fi
    if [ $i -eq 15 ]; then
        err "Redis did not become ready in 15s"
        exit 1
    fi
    sleep 1
done

info "Waiting for API to be ready..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
        ok "API is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        err "API did not become ready in 30s"
        docker compose logs api | tail -30
        exit 1
    fi
    sleep 2
done

# =============================================================================
# 5. Run migrations
# =============================================================================
section "[5/6] Running database migrations..."
docker compose exec -T api alembic upgrade head
ok "Migrations applied (001→004)"

# =============================================================================
# 6. Seed data
# =============================================================================
section "[6/6] Seeding initial data..."
info "Syncing mock jobs from provider..."

# Need a token to call the sync endpoint — create a temp user
SEED_EMAIL="seed_setup@example.com"
SEED_PASS="SeedSetup123"

# Register (ignore error if already exists)
REG_RESP=$(curl -sf -X POST http://localhost:8000/api/v1/auth/register \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$SEED_EMAIL\",\"password\":\"$SEED_PASS\",\"full_name\":\"Setup\"}" \
    2>/dev/null || true)

# Login to get token
LOGIN_RESP=$(curl -sf -X POST http://localhost:8000/api/v1/auth/login \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$SEED_EMAIL\",\"password\":\"$SEED_PASS\"}" 2>/dev/null)

TOKEN=$(echo "$LOGIN_RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['tokens']['access_token'])" 2>/dev/null || echo "")

if [ -n "$TOKEN" ]; then
    SYNC_RESP=$(curl -sf -X POST "http://localhost:8000/api/v1/jobs/sync?provider=mock&limit=100" \
        -H "Authorization: Bearer $TOKEN" 2>/dev/null || echo "{}")
    CREATED=$(echo "$SYNC_RESP" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('created',0)+d.get('updated',0))" 2>/dev/null || echo "0")
    ok "$CREATED jobs synced from mock provider"
else
    warn "Could not sync jobs (API may still be warming up) — run: make db-shell"
fi

# =============================================================================
# Summary
# =============================================================================
echo ""
echo -e "${BOLD}======================================"
echo -e "  Setup Complete! ✓"
echo -e "======================================${NC}"
echo ""
echo -e "  ${BOLD}Services:${NC}"
echo -e "    Frontend  →  ${GREEN}http://localhost:3000${NC}"
echo -e "    API       →  ${GREEN}http://localhost:8000${NC}"
echo -e "    API Docs  →  ${GREEN}http://localhost:8000/docs${NC}"
echo ""
echo -e "  ${BOLD}Next steps:${NC}"
echo -e "    1. Open ${GREEN}http://localhost:3000/register${NC} and create an account"
echo -e "    2. Upload your resume (PDF, DOCX, or TXT)"
echo -e "    3. Click ${BOLD}Run Matching${NC} to score jobs with AI"
echo ""
echo -e "  ${BOLD}Developer commands:${NC}"
echo -e "    make logs          # tail all service logs"
echo -e "    make test          # run test suite"
echo -e "    make down          # stop all services"
echo -e "    python smoke_test.py  # validate running stack"
echo ""
