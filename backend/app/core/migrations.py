from sqlalchemy import text
from sqlalchemy.future import select
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.saas import (
    SubscriptionPlan,
    PortalCatalog,
    PlanPortalAccess,
    FeatureFlag,
)

DEFAULT_PLANS = [
    {
        "plan_key": "free",
        "name": "Free Starter",
        "tier_level": 1,
        "max_connected_portals": 4,
        "max_daily_applications": 5,
        "daemon_interval_hours": 12,
        "auto_apply_enabled": False,
        "portal_sync_enabled": False,
        "monthly_price_cents": 0,
    },
    {
        "plan_key": "pro",
        "name": "Pro Hunter",
        "tier_level": 2,
        "max_connected_portals": 8,
        "max_daily_applications": 25,
        "daemon_interval_hours": 6,
        "auto_apply_enabled": True,
        "portal_sync_enabled": True,
        "monthly_price_cents": 2900,
    },
    {
        "plan_key": "enterprise",
        "name": "Enterprise Autonomous",
        "tier_level": 3,
        "max_connected_portals": 99,
        "max_daily_applications": 100,
        "daemon_interval_hours": 2,
        "auto_apply_enabled": True,
        "portal_sync_enabled": True,
        "monthly_price_cents": 7900,
    },
]

DEFAULT_PORTALS = [
    {
        "platform_key": "greenhouse",
        "name": "Greenhouse",
        "auth_type": "public_ats",
        "domains": ["greenhouse.io", "boards.greenhouse.io"],
        "auth_cookie_names": [],
        "login_url": "https://boards.greenhouse.io/",
        "api_base_url": "https://boards-api.greenhouse.io/v1",
        "min_tier_level": 1,
        "feature_flag_key": "portal.greenhouse",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 1,
    },
    {
        "platform_key": "lever",
        "name": "Lever",
        "auth_type": "public_ats",
        "domains": ["lever.co", "jobs.lever.co"],
        "auth_cookie_names": [],
        "login_url": "https://jobs.lever.co/",
        "api_base_url": "https://api.lever.co/v0",
        "min_tier_level": 1,
        "feature_flag_key": "portal.lever",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 2,
    },
    {
        "platform_key": "remotive",
        "name": "Remotive",
        "auth_type": "public_ats",
        "domains": ["remotive.com"],
        "auth_cookie_names": [],
        "login_url": "https://remotive.com/",
        "api_base_url": "https://remotive.com/api",
        "min_tier_level": 1,
        "feature_flag_key": "portal.remotive",
        "supports_scraping": True,
        "supports_auto_apply": False,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 3,
    },
    {
        "platform_key": "arbeitnow",
        "name": "Arbeitnow",
        "auth_type": "public_ats",
        "domains": ["arbeitnow.com"],
        "auth_cookie_names": [],
        "login_url": "https://www.arbeitnow.com/",
        "api_base_url": "https://www.arbeitnow.com/api",
        "min_tier_level": 1,
        "feature_flag_key": "portal.arbeitnow",
        "supports_scraping": True,
        "supports_auto_apply": False,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 4,
    },
    {
        "platform_key": "linkedin",
        "name": "LinkedIn",
        "auth_type": "session_cookie",
        "domains": ["linkedin.com"],
        "auth_cookie_names": ["li_at"],
        "login_url": "https://www.linkedin.com/login",
        "api_base_url": None,
        "min_tier_level": 2,
        "feature_flag_key": "portal.linkedin",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": True,
        "is_enabled": True,
        "sort_order": 5,
    },
    {
        "platform_key": "naukri",
        "name": "Naukri",
        "auth_type": "session_cookie",
        "domains": ["naukri.com", "my.naukri.com"],
        "auth_cookie_names": ["nauk_at", "nauk_rt", "nauk_acc", "NK_AT", "MYNAUKRI", "nauk_sid", "PHPSESSID"],
        "login_url": "https://www.naukri.com/nlogin/login",
        "api_base_url": None,
        "min_tier_level": 2,
        "feature_flag_key": "portal.naukri",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": True,
        "is_enabled": True,
        "sort_order": 6,
    },
    {
        "platform_key": "indeed",
        "name": "Indeed",
        "auth_type": "session_cookie",
        "domains": ["indeed.com", "indeed.co.in"],
        "auth_cookie_names": ["SURF", "SHARED_SESSION", "SH_SESS", "PPID", "CTK"],
        "login_url": "https://secure.indeed.com/auth",
        "api_base_url": None,
        "min_tier_level": 2,
        "feature_flag_key": "portal.indeed",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": True,
        "is_enabled": True,
        "sort_order": 7,
    },
    {
        "platform_key": "glassdoor",
        "name": "Glassdoor",
        "auth_type": "session_cookie",
        "domains": ["glassdoor.com", "glassdoor.co.in"],
        "auth_cookie_names": ["gdId", "GSESSIONID", "cass"],
        "login_url": "https://www.glassdoor.com/profile/login_input.htm",
        "api_base_url": None,
        "min_tier_level": 2,
        "feature_flag_key": "portal.glassdoor",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 8,
    },
    {
        "platform_key": "upwork",
        "name": "Upwork (Freelance)",
        "auth_type": "session_cookie",
        "domains": ["upwork.com"],
        "auth_cookie_names": ["oauth2_global_js_token", "master_access_token", "user_uid"],
        "login_url": "https://www.upwork.com/ab/account-security/login",
        "api_base_url": None,
        "min_tier_level": 3,
        "feature_flag_key": "portal.upwork",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": True,
        "is_enabled": True,
        "sort_order": 9,
    },
    {
        "platform_key": "monster",
        "name": "Monster",
        "auth_type": "session_cookie",
        "domains": ["monster.com", "foundit.in"],
        "auth_cookie_names": ["session", "token"],
        "login_url": "https://www.monster.com/",
        "api_base_url": None,
        "min_tier_level": 3,
        "feature_flag_key": "portal.monster",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 10,
    },
    {
        "platform_key": "jobright",
        "name": "Jobright",
        "auth_type": "session_cookie",
        "domains": ["jobright.ai"],
        "auth_cookie_names": ["session", "token", "access_token"],
        "login_url": "https://jobright.ai/",
        "api_base_url": None,
        "min_tier_level": 3,
        "feature_flag_key": "portal.jobright",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 11,
    },
    {
        "platform_key": "workindia",
        "name": "WorkIndia",
        "auth_type": "session_cookie",
        "domains": ["workindia.in"],
        "auth_cookie_names": ["session", "token"],
        "login_url": "https://www.workindia.in/",
        "api_base_url": None,
        "min_tier_level": 3,
        "feature_flag_key": "portal.workindia",
        "supports_scraping": True,
        "supports_auto_apply": True,
        "supports_profile_sync": False,
        "is_enabled": True,
        "sort_order": 12,
    },
]

DEFAULT_FEATURE_FLAGS = [
    {"flag_key": "daemon_24_7", "description": "Allow 24/7 scheduled background scraping & job matching", "default_enabled": True, "min_tier_level": 1},
    {"flag_key": "auto_apply", "description": "Allow autonomous Playwright form submission", "default_enabled": True, "min_tier_level": 2},
    {"flag_key": "portal_profile_sync", "description": "Sync Master Profile fields to connected external portals", "default_enabled": True, "min_tier_level": 2},
    {"flag_key": "ai_interview_prep", "description": "Generate AI interview dossiers and STAR talking points", "default_enabled": True, "min_tier_level": 1},
] + [
    {
        "flag_key": p["feature_flag_key"],
        "description": f"Access to {p['name']} portal",
        "default_enabled": p["is_enabled"],
        "min_tier_level": p["min_tier_level"],
    }
    for p in DEFAULT_PORTALS
    if p.get("feature_flag_key")
]

ALTER_STATEMENTS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS preferred_locations JSONB DEFAULT '[]'::jsonb",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS excluded_companies JSONB DEFAULT '[]'::jsonb",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS daemon_enabled BOOLEAN DEFAULT TRUE",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS auto_apply_review_mode BOOLEAN DEFAULT FALSE",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS min_match_score DOUBLE PRECISION DEFAULT 75.0",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS resume_master_path VARCHAR(255)",
    "ALTER TABLE candidate_profiles DROP CONSTRAINT IF EXISTS candidate_profiles_email_key",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_candidate_profiles_user_id_unique ON candidate_profiles(user_id) WHERE user_id IS NOT NULL",
    "ALTER TABLE job_listings ADD COLUMN IF NOT EXISTS portal_id VARCHAR(36) REFERENCES portal_catalog(id) ON DELETE SET NULL",
    "ALTER TABLE job_listings ADD COLUMN IF NOT EXISTS scraped_at TIMESTAMPTZ DEFAULT NOW()",
    "ALTER TABLE application_records ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE",
    "ALTER TABLE application_records ADD COLUMN IF NOT EXISTS user_job_match_id VARCHAR(36) REFERENCES user_job_matches(id) ON DELETE SET NULL",
    "ALTER TABLE interview_preps ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE",
    "ALTER TABLE interview_preps ADD COLUMN IF NOT EXISTS job_id VARCHAR(36) REFERENCES job_listings(id) ON DELETE SET NULL",
    "CREATE TABLE IF NOT EXISTS saas_migrations (migration_key VARCHAR(80) PRIMARY KEY, applied_at TIMESTAMPTZ DEFAULT NOW())",
    "ALTER TABLE job_listings ADD COLUMN IF NOT EXISTS posted_at TIMESTAMPTZ",
    "ALTER TABLE job_listings ALTER COLUMN external_id TYPE VARCHAR(255)",
    "CREATE INDEX IF NOT EXISTS ix_job_listings_posted_at ON job_listings(posted_at)",
    "ALTER TABLE candidate_profiles ADD COLUMN IF NOT EXISTS freshness_preference VARCHAR(10) DEFAULT '3d'",
]


async def run_saas_migrations_and_seed() -> None:
    """Apply safe schema updates and seed SaaS plans, portal catalog, flags, and access matrix."""
    async with AsyncSessionLocal() as db:
        for stmt in ALTER_STATEMENTS:
            await db.execute(text(stmt))
        await db.commit()

        # 1. Seed Subscription Plans
        plans_by_key = {}
        for item in DEFAULT_PLANS:
            res = await db.execute(select(SubscriptionPlan).filter(SubscriptionPlan.plan_key == item["plan_key"]))
            plan = res.scalars().first()
            if not plan:
                plan = SubscriptionPlan(**item)
                db.add(plan)
                await db.flush()
            plans_by_key[item["plan_key"]] = plan

        # 2. Seed Feature Flags
        for flag_data in DEFAULT_FEATURE_FLAGS:
            res = await db.execute(select(FeatureFlag).filter(FeatureFlag.flag_key == flag_data["flag_key"]))
            flag = res.scalars().first()
            if not flag:
                db.add(FeatureFlag(**flag_data))

        # 3. Seed Portal Catalog
        portals_by_key = {}
        for p_data in DEFAULT_PORTALS:
            res = await db.execute(select(PortalCatalog).filter(PortalCatalog.platform_key == p_data["platform_key"]))
            portal = res.scalars().first()
            if not portal:
                portal = PortalCatalog(**p_data)
                db.add(portal)
                await db.flush()
            portals_by_key[p_data["platform_key"]] = portal

        await db.commit()

        # 4. Seed PlanPortalAccess defaults where missing
        for plan in plans_by_key.values():
            for portal in portals_by_key.values():
                res = await db.execute(
                    select(PlanPortalAccess).filter(
                        PlanPortalAccess.plan_id == plan.id,
                        PlanPortalAccess.portal_id == portal.id,
                    )
                )
                if not res.scalars().first():
                    tier_ok = plan.tier_level >= portal.min_tier_level
                    db.add(
                        PlanPortalAccess(
                            plan_id=plan.id,
                            portal_id=portal.id,
                            can_scrape=bool(tier_ok and portal.supports_scraping),
                            can_auto_apply=bool(tier_ok and plan.auto_apply_enabled and portal.supports_auto_apply),
                            can_sync_profile=bool(tier_ok and plan.portal_sync_enabled and portal.supports_profile_sync),
                        )
                    )

        # 5. Backfill job_listings.portal_id
        for pkey, portal in portals_by_key.items():
            await db.execute(
                text(
                    "UPDATE job_listings SET portal_id = :pid "
                    "WHERE portal_id IS NULL AND LOWER(platform) = :pkey"
                ),
                {"pid": portal.id, "pkey": pkey},
            )

        # 6. One-time upgrade: enable job discovery scraping for session-based portals on existing DBs
        mig_key = "enable_connected_portal_scraping_v1"
        already_ran = (
            await db.execute(
                text("SELECT 1 FROM saas_migrations WHERE migration_key = :k"),
                {"k": mig_key},
            )
        ).first()
        if not already_ran:
            session_keys = ("linkedin", "naukri", "indeed", "glassdoor", "upwork", "monster", "jobright", "workindia")
            for pkey in session_keys:
                portal = portals_by_key.get(pkey)
                if not portal:
                    continue
                portal.supports_scraping = True
                for plan in plans_by_key.values():
                    if plan.tier_level >= portal.min_tier_level:
                        acc_res = await db.execute(
                            select(PlanPortalAccess).filter(
                                PlanPortalAccess.plan_id == plan.id,
                                PlanPortalAccess.portal_id == portal.id,
                            )
                        )
                        acc = acc_res.scalars().first()
                        if acc:
                            acc.can_scrape = True
            await db.execute(
                text("INSERT INTO saas_migrations (migration_key) VALUES (:k) ON CONFLICT DO NOTHING"),
                {"k": mig_key},
            )

        await db.commit()
