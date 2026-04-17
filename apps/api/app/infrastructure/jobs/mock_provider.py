"""
Mock Job Provider.

Generates 60 realistic, deterministically-seeded job listings covering:
    - Backend Engineering     (10 jobs)
    - Frontend Engineering    (10 jobs)
    - DevOps / Platform       (10 jobs)
    - Data / ML Engineering   (10 jobs)
    - Product Management      (10 jobs)
    - Full-Stack Engineering  (10 jobs)

Seed is fixed at 42 — same 60 jobs every run.
This guarantees reproducible match engine scores in Phase 6 tests.

Companies, locations, and salary ranges are realistic but fictional.
"""

from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime, timedelta

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource
from app.domain.job.schemas import NormalisedJob, SalaryRange
from app.infrastructure.jobs.base import BaseJobProvider
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

# ── Seed data ──────────────────────────────────────────────────────────────────

_COMPANIES = [
    "Stripe", "Vercel", "PlanetScale", "Render", "Fly.io",
    "Linear", "Raycast", "Clerk", "Supabase", "Neon",
    "Turso", "Railway", "Retool", "Temporal", "Dagger",
    "Grafana Labs", "Datadog", "Sentry", "PostHog", "Highlight",
]

_LOCATIONS = [
    "San Francisco, CA", "New York, NY", "Seattle, WA",
    "Austin, TX", "Boston, MA", "Remote", "Remote (US)",
    "Remote (Worldwide)", "Denver, CO", "Chicago, IL",
]

_JOB_FAMILIES: list[dict] = [
    {
        "family": "Backend Engineering",
        "titles": [
            "Backend Engineer", "Senior Backend Engineer",
            "Staff Software Engineer (Backend)", "Principal Backend Engineer",
            "Software Engineer II — API Platform", "Senior Software Engineer — Infrastructure",
            "Backend Engineer — Payments", "Software Engineer — Core Services",
            "Senior Engineer — Developer Platform", "Lead Backend Engineer",
        ],
        "skills_required": [
            ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
            ["Go", "gRPC", "Kubernetes", "PostgreSQL", "Terraform"],
            ["Java", "Spring Boot", "Kafka", "MySQL", "AWS"],
            ["Python", "Django", "Celery", "Redis", "PostgreSQL"],
            ["Node.js", "TypeScript", "PostgreSQL", "Redis", "AWS"],
            ["Rust", "Tokio", "PostgreSQL", "gRPC", "Kubernetes"],
            ["Python", "FastAPI", "Celery", "Redis", "Stripe API"],
            ["Go", "PostgreSQL", "Redis", "Docker", "Kubernetes"],
            ["Python", "GraphQL", "PostgreSQL", "Docker", "CI/CD"],
            ["Node.js", "Express", "MongoDB", "Redis", "Kafka"],
        ],
        "skills_preferred": [
            ["Kafka", "Kubernetes", "Terraform", "OpenTelemetry"],
            ["Rust", "eBPF", "Distributed Systems"],
            ["Elasticsearch", "Spark", "Flink"],
            ["RabbitMQ", "Elasticsearch", "AWS Lambda"],
            ["GraphQL", "Prisma", "tRPC"],
            ["WebAssembly", "eBPF", "Prometheus"],
            ["Plaid API", "Webhooks", "PCI-DSS"],
            ["Service Mesh", "Istio", "OpenTelemetry"],
            ["Datadog", "OpenTelemetry", "gRPC"],
            ["Apache Flink", "ClickHouse", "Elasticsearch"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.PRINCIPAL,
            ExperienceLevel.LEAD, ExperienceLevel.MID, ExperienceLevel.SENIOR,
            ExperienceLevel.MID, ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (140000, 180000), (170000, 220000), (210000, 270000), (230000, 290000),
            (130000, 165000), (180000, 230000), (145000, 190000), (135000, 175000),
            (175000, 225000), (220000, 280000),
        ],
    },
    {
        "family": "Frontend Engineering",
        "titles": [
            "Frontend Engineer", "Senior Frontend Engineer",
            "Staff Frontend Engineer", "React Engineer",
            "Senior React Engineer", "UI Engineer",
            "Frontend Engineer — Design Systems", "Senior UI Engineer",
            "Principal Frontend Engineer", "Lead Frontend Engineer",
        ],
        "skills_required": [
            ["React", "TypeScript", "CSS", "Webpack", "Jest"],
            ["React", "TypeScript", "Next.js", "GraphQL", "Cypress"],
            ["React", "TypeScript", "Storybook", "Vite", "Tailwind CSS"],
            ["React", "Redux", "TypeScript", "Testing Library", "CSS-in-JS"],
            ["React", "TypeScript", "Next.js", "TanStack Query", "Zustand"],
            ["React", "TypeScript", "Three.js", "WebGL", "CSS"],
            ["React", "TypeScript", "Storybook", "Figma", "CSS"],
            ["Vue.js", "TypeScript", "Nuxt", "Pinia", "Vitest"],
            ["React", "TypeScript", "Next.js", "Web Vitals", "A11y"],
            ["React", "TypeScript", "Micro-frontends", "Module Federation"],
        ],
        "skills_preferred": [
            ["Next.js", "Tailwind CSS", "Playwright"],
            ["Relay", "Apollo Client", "Framer Motion"],
            ["Chromatic", "Playwright", "Web Components"],
            ["React Query", "SWR", "Jotai"],
            ["shadcn/ui", "Radix UI", "Framer Motion"],
            ["WebGPU", "GLSL", "Canvas API"],
            ["Design Tokens", "Style Dictionary", "Chromatic"],
            ["Pinia", "VueUse", "Vitest"],
            ["Lighthouse", "Core Web Vitals", "Edge Runtime"],
            ["Turborepo", "Changesets", "Lerna"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.PRINCIPAL,
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.MID,
            ExperienceLevel.SENIOR, ExperienceLevel.MID, ExperienceLevel.PRINCIPAL, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (130000, 165000), (160000, 210000), (200000, 260000), (135000, 170000),
            (165000, 215000), (140000, 180000), (170000, 220000), (125000, 160000),
            (205000, 265000), (215000, 275000),
        ],
    },
    {
        "family": "DevOps / Platform",
        "titles": [
            "DevOps Engineer", "Senior DevOps Engineer",
            "Platform Engineer", "Senior Platform Engineer",
            "Site Reliability Engineer", "Senior SRE",
            "Infrastructure Engineer", "Staff Platform Engineer",
            "Cloud Engineer", "Lead Infrastructure Engineer",
        ],
        "skills_required": [
            ["Kubernetes", "Terraform", "AWS", "Docker", "Helm"],
            ["Kubernetes", "Terraform", "GCP", "ArgoCD", "Prometheus"],
            ["Kubernetes", "Terraform", "AWS", "Python", "CI/CD"],
            ["Kubernetes", "Terraform", "Azure", "Helm", "GitOps"],
            ["Kubernetes", "Go", "Prometheus", "Grafana", "Python"],
            ["Kubernetes", "SLO/SLI", "Prometheus", "Go", "Incident Response"],
            ["Terraform", "AWS", "Ansible", "Python", "Docker"],
            ["Kubernetes", "Terraform", "AWS", "Crossplane", "Go"],
            ["AWS", "Terraform", "Python", "CloudFormation", "Lambda"],
            ["Kubernetes", "Terraform", "AWS", "Rust", "eBPF"],
        ],
        "skills_preferred": [
            ["ArgoCD", "Flux", "Crossplane", "OpenTelemetry"],
            ["Cilium", "Istio", "Vault", "External Secrets"],
            ["Pulumi", "CDK", "DataDog", "PagerDuty"],
            ["Flux", "Pulumi", "Vault", "OPA"],
            ["Chaos Engineering", "Gameday", "Runbooks"],
            ["OpenTelemetry", "eBPF", "Distributed Tracing"],
            ["Packer", "Vault", "Consul", "Nomad"],
            ["Cluster API", "Karpenter", "KEDA"],
            ["CDK", "Pulumi", "Step Functions", "EventBridge"],
            ["Falco", "OPA", "Tetragon", "SPIFFE"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.MID,
            ExperienceLevel.SENIOR, ExperienceLevel.MID, ExperienceLevel.SENIOR,
            ExperienceLevel.MID, ExperienceLevel.PRINCIPAL, ExperienceLevel.MID, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (135000, 170000), (165000, 215000), (145000, 185000), (175000, 225000),
            (150000, 195000), (185000, 240000), (140000, 178000), (210000, 270000),
            (138000, 175000), (220000, 285000),
        ],
    },
    {
        "family": "Data / ML Engineering",
        "titles": [
            "Data Engineer", "Senior Data Engineer",
            "ML Engineer", "Senior ML Engineer",
            "Data Platform Engineer", "Staff ML Engineer",
            "Analytics Engineer", "Senior Analytics Engineer",
            "MLOps Engineer", "Lead Data Engineer",
        ],
        "skills_required": [
            ["Python", "Spark", "Airflow", "dbt", "PostgreSQL"],
            ["Python", "Spark", "Kafka", "dbt", "Snowflake"],
            ["Python", "PyTorch", "Kubernetes", "MLflow", "FastAPI"],
            ["Python", "PyTorch", "TensorFlow", "Kubeflow", "Triton"],
            ["Python", "Spark", "dbt", "Airflow", "Databricks"],
            ["Python", "PyTorch", "Kubernetes", "Ray", "MLflow"],
            ["SQL", "dbt", "Looker", "Python", "BigQuery"],
            ["SQL", "dbt", "Snowflake", "Airflow", "Python"],
            ["Python", "Kubernetes", "MLflow", "Seldon", "ArgoCD"],
            ["Python", "Spark", "Kafka", "Flink", "ClickHouse"],
        ],
        "skills_preferred": [
            ["ClickHouse", "Iceberg", "Delta Lake", "Trino"],
            ["Flink", "Iceberg", "Trino", "DuckDB"],
            ["Transformers", "LangChain", "ONNX", "vLLM"],
            ["CUDA", "TensorRT", "LoRA", "vLLM"],
            ["Unity Catalog", "Apache Iceberg", "Delta Live Tables"],
            ["LLM Fine-tuning", "RLHF", "vLLM", "SGLang"],
            ["Hex", "Metabase", "Monte Carlo", "Great Expectations"],
            ["Cube", "Semantic Layer", "Monte Carlo"],
            ["Feast", "Tecton", "BentoML", "Evidently"],
            ["Iceberg", "Paimon", "Hudi", "StarRocks"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.MID,
            ExperienceLevel.SENIOR, ExperienceLevel.MID, ExperienceLevel.PRINCIPAL,
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.MID, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (140000, 178000), (175000, 225000), (155000, 200000), (185000, 240000),
            (150000, 192000), (215000, 275000), (130000, 168000), (160000, 208000),
            (155000, 198000), (210000, 270000),
        ],
    },
    {
        "family": "Product Management",
        "titles": [
            "Product Manager", "Senior Product Manager",
            "Principal Product Manager", "Group Product Manager",
            "Product Manager — Platform", "Senior PM — Growth",
            "Product Manager — API", "Staff Product Manager",
            "PM — Developer Experience", "Lead Product Manager",
        ],
        "skills_required": [
            ["Product Strategy", "Roadmapping", "SQL", "User Research", "Agile"],
            ["Product Strategy", "SQL", "A/B Testing", "User Research", "OKRs"],
            ["Product Strategy", "SQL", "Stakeholder Management", "Go-to-Market"],
            ["Product Strategy", "P&L", "Cross-functional Leadership", "OKRs"],
            ["Platform Strategy", "API Design", "SQL", "Developer Empathy"],
            ["Growth", "A/B Testing", "SQL", "Funnel Analysis", "Experimentation"],
            ["API Product", "OpenAPI", "Developer Experience", "SQL"],
            ["Product Vision", "Executive Communication", "OKRs", "SQL"],
            ["Developer Tools", "API Strategy", "User Research", "Metrics"],
            ["Product Strategy", "OKRs", "Team Leadership", "Roadmapping"],
        ],
        "skills_preferred": [
            ["Python", "Mixpanel", "Amplitude", "Figma"],
            ["Python", "Tableau", "dbt", "Figma"],
            ["Python", "Looker", "Figma", "Miro"],
            ["Finance Modeling", "Looker", "Figma"],
            ["GraphQL", "REST API", "OpenAPI", "Postman"],
            ["Revenue Modeling", "Cohort Analysis", "Amplitude"],
            ["Postman", "gRPC", "Webhook Design"],
            ["OKR Frameworks", "Tableau", "Executive Storytelling"],
            ["GitHub", "Linear", "Figma", "Changelog"],
            ["Portfolio Management", "Strategic Finance", "Figma"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.PRINCIPAL,
            ExperienceLevel.LEAD, ExperienceLevel.MID, ExperienceLevel.SENIOR,
            ExperienceLevel.MID, ExperienceLevel.PRINCIPAL, ExperienceLevel.SENIOR, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (130000, 165000), (160000, 210000), (195000, 255000), (210000, 270000),
            (135000, 172000), (162000, 212000), (138000, 178000), (200000, 260000),
            (165000, 215000), (215000, 275000),
        ],
    },
    {
        "family": "Full-Stack Engineering",
        "titles": [
            "Full-Stack Engineer", "Senior Full-Stack Engineer",
            "Software Engineer (Full-Stack)", "Staff Full-Stack Engineer",
            "Full-Stack Engineer — Consumer", "Senior Software Engineer",
            "Full-Stack Engineer — Platform", "Full-Stack Engineer — Growth",
            "Principal Software Engineer", "Lead Full-Stack Engineer",
        ],
        "skills_required": [
            ["React", "TypeScript", "Node.js", "PostgreSQL", "Docker"],
            ["React", "TypeScript", "Python", "FastAPI", "PostgreSQL"],
            ["Next.js", "TypeScript", "Node.js", "PostgreSQL", "Redis"],
            ["React", "TypeScript", "Go", "PostgreSQL", "Kubernetes"],
            ["React", "TypeScript", "Node.js", "MongoDB", "Redis"],
            ["React", "TypeScript", "Python", "Django", "PostgreSQL"],
            ["Next.js", "TypeScript", "Node.js", "PostgreSQL", "Kafka"],
            ["React", "TypeScript", "Node.js", "A/B Testing", "Analytics"],
            ["React", "TypeScript", "Go", "PostgreSQL", "Distributed Systems"],
            ["Next.js", "TypeScript", "Python", "PostgreSQL", "Kubernetes"],
        ],
        "skills_preferred": [
            ["GraphQL", "Prisma", "Tailwind CSS", "Docker"],
            ["GraphQL", "SQLAlchemy", "Celery", "Redis"],
            ["GraphQL", "tRPC", "Tailwind CSS", "Vercel"],
            ["gRPC", "Terraform", "Kafka", "OpenTelemetry"],
            ["GraphQL", "Stripe", "WebSockets", "PWA"],
            ["React Query", "Celery", "ElasticSearch"],
            ["tRPC", "Prisma", "Kafka", "Redis"],
            ["Amplitude", "LaunchDarkly", "Statsig"],
            ["Kubernetes", "Terraform", "OpenTelemetry"],
            ["GraphQL", "Celery", "Temporal", "OpenTelemetry"],
        ],
        "levels": [
            ExperienceLevel.MID, ExperienceLevel.SENIOR, ExperienceLevel.MID,
            ExperienceLevel.PRINCIPAL, ExperienceLevel.MID, ExperienceLevel.SENIOR,
            ExperienceLevel.SENIOR, ExperienceLevel.MID, ExperienceLevel.PRINCIPAL, ExperienceLevel.LEAD,
        ],
        "salary_ranges": [
            (132000, 168000), (165000, 215000), (138000, 175000), (205000, 265000),
            (135000, 170000), (160000, 208000), (170000, 220000), (138000, 178000),
            (208000, 268000), (218000, 280000),
        ],
    },
]

_DESCRIPTIONS: dict[str, str] = {
    "Backend Engineering": (
        "We're looking for a talented {title} to join our engineering team. "
        "You'll design, build, and scale the backend systems that power our product. "
        "You'll work closely with our platform, data, and frontend teams to deliver "
        "reliable, high-performance APIs and services. Our stack runs on {skills}. "
        "We believe in strong code review culture, high test coverage, and blameless postmortems."
    ),
    "Frontend Engineering": (
        "We're hiring a {title} to craft beautiful, performant user interfaces "
        "that our customers love. You'll collaborate directly with designers, "
        "product managers, and backend engineers to ship features end-to-end. "
        "Our frontend stack is built on {skills}. "
        "We care deeply about accessibility, web performance, and developer experience."
    ),
    "DevOps / Platform": (
        "Join our platform team as a {title} and help us build the infrastructure "
        "that runs our product at scale. You'll own our Kubernetes clusters, "
        "CI/CD pipelines, and cloud infrastructure. We use {skills} extensively. "
        "We operate with high autonomy, on-call rotations, and a strong SRE mindset."
    ),
    "Data / ML Engineering": (
        "We're seeking a {title} to build the data and ML foundations of our platform. "
        "You'll design data pipelines, feature stores, and model serving infrastructure. "
        "Our data stack leverages {skills}. "
        "You'll work alongside data scientists and product analysts to turn insights into impact."
    ),
    "Product Management": (
        "We're looking for a {title} to drive the vision and execution of our product. "
        "You'll define strategy, prioritise the roadmap, and collaborate with engineering, "
        "design, and go-to-market teams. You're comfortable with {skills} "
        "and can translate complex technical trade-offs into clear business decisions."
    ),
    "Full-Stack Engineering": (
        "We're hiring a {title} to build features across our entire stack. "
        "You'll work on everything from React components to FastAPI endpoints and "
        "PostgreSQL schemas. Our stack includes {skills}. "
        "We ship fast, review thoroughly, and deploy multiple times a day."
    ),
}


class MockJobProvider(BaseJobProvider):
    """
    Deterministic mock job provider.

    Returns 60 pre-seeded jobs (10 per role family). The seed is fixed
    so job IDs and content are stable across restarts — essential for
    reproducible match engine scoring in tests.
    """

    def __init__(self) -> None:
        self._jobs: list[NormalisedJob] = []
        self._built = False

    @property
    def source_name(self) -> str:
        return "mock"

    async def fetch(
        self,
        *,
        keywords: list[str] | None = None,
        location: str | None = None,
        limit: int = 100,
    ) -> list[NormalisedJob]:
        if not self._built:
            self._jobs = self._build_all_jobs()
            self._built = True

        jobs = self._jobs

        # Simple keyword filter (title + skills)
        if keywords:
            kw_lower = [k.lower() for k in keywords]
            jobs = [
                j for j in jobs
                if any(
                    kw in j.title.lower() or
                    any(kw in s.lower() for s in j.skills_required)
                    for kw in kw_lower
                )
            ]

        # Location filter
        if location:
            loc_lower = location.lower()
            jobs = [
                j for j in jobs
                if loc_lower in j.location.lower() or j.is_remote
            ]

        logger.info(
            "mock_provider_fetch",
            total=len(self._jobs),
            filtered=len(jobs),
            keywords=keywords,
            location=location,
        )
        return jobs[:limit]

    def _build_all_jobs(self) -> list[NormalisedJob]:
        rng = random.Random(42)  # Fixed seed for reproducibility
        jobs: list[NormalisedJob] = []

        base_date = datetime(2024, 1, 15, tzinfo=UTC)

        for family_data in _JOB_FAMILIES:
            family = family_data["family"]
            titles: list[str] = family_data["titles"]  # type: ignore[assignment]
            all_required: list[list[str]] = family_data["skills_required"]  # type: ignore[assignment]
            all_preferred: list[list[str]] = family_data["skills_preferred"]  # type: ignore[assignment]
            levels: list[ExperienceLevel] = family_data["levels"]  # type: ignore[assignment]
            salary_ranges: list[tuple[int, int]] = family_data["salary_ranges"]  # type: ignore[assignment]

            for i, title in enumerate(titles):
                company = rng.choice(_COMPANIES)
                location = rng.choice(_LOCATIONS)
                is_remote = "remote" in location.lower()
                skills_req = all_required[i]
                skills_pref = all_preferred[i]
                level = levels[i]
                sal_min, sal_max = salary_ranges[i]
                posted_days_ago = rng.randint(1, 30)

                ext_id = str(uuid.UUID(int=rng.getrandbits(128)))

                description_template = _DESCRIPTIONS[family]
                description = description_template.format(
                    title=title,
                    skills=", ".join(skills_req[:4]),
                )

                requirements = (
                    f"Requirements:\n"
                    + "\n".join(f"• {s}" for s in skills_req)
                    + f"\n\nNice to have:\n"
                    + "\n".join(f"• {s}" for s in skills_pref[:3])
                )

                job = NormalisedJob(
                    external_id=ext_id,
                    source=JobSource.MOCK,
                    title=title,
                    company=company,
                    location=location,
                    is_remote=is_remote,
                    description=description,
                    requirements=requirements,
                    employment_type=EmploymentType.FULL_TIME,
                    experience_level=level,
                    skills_required=skills_req,
                    skills_preferred=skills_pref,
                    salary=SalaryRange(
                        min_amount=sal_min,
                        max_amount=sal_max,
                        currency="USD",
                        period="year",
                    ),
                    apply_url=f"https://jobs.example.com/{ext_id}",
                    posted_at=base_date - timedelta(days=posted_days_ago),
                )
                jobs.append(job)

        return jobs
