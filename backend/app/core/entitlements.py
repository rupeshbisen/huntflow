import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func

from backend.app.models.job import JobListing
from backend.app.models.saas import (
    FeatureFlag,
    PlanPortalAccess,
    PortalCatalog,
    SubscriptionPlan,
    User,
    UserFeatureOverride,
    UserJobMatch,
    UserPlatformConnection,
)


async def resolve_user_entitlements(db: AsyncSession, user: User) -> Dict[str, Any]:
    """
    Evaluate effective SaaS plan limits, global/tier feature flags, per-user overrides,
    and dynamic portal catalog access + user session connection state.
    """
    plan_res = await db.execute(select(SubscriptionPlan).filter(SubscriptionPlan.id == user.plan_id))
    plan = plan_res.scalars().first()
    if not plan:
        fallback_res = await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.tier_level.asc()).limit(1))
        plan = fallback_res.scalars().first()

    tier_level = int(plan.tier_level) if plan else 1
    now = datetime.datetime.now(datetime.timezone.utc)

    # 1. Load Feature Flags & active per-user overrides
    flags_res = await db.execute(select(FeatureFlag))
    flags = flags_res.scalars().all()

    ovr_res = await db.execute(
        select(UserFeatureOverride).filter(UserFeatureOverride.user_id == user.id)
    )
    overrides: Dict[str, UserFeatureOverride] = {}
    for ovr in ovr_res.scalars().all():
        if ovr.expires_at and ovr.expires_at < now:
            continue
        overrides[ovr.flag_key] = ovr

    effective_flags: Dict[str, Dict[str, Any]] = {}
    for flag in flags:
        ovr = overrides.get(flag.flag_key)
        if ovr is not None:
            enabled = bool(ovr.is_enabled)
            source = "user_override"
        else:
            enabled = bool(flag.default_enabled and tier_level >= flag.min_tier_level)
            source = "plan_tier"
        effective_flags[flag.flag_key] = {
            "enabled": enabled,
            "source": source,
            "min_tier_level": flag.min_tier_level,
            "description": flag.description,
        }

    # 2. Load Dynamic Portal Catalog, Plan Matrix & User Session Connections
    portals_res = await db.execute(select(PortalCatalog).order_by(PortalCatalog.sort_order.asc(), PortalCatalog.name.asc()))
    portals = portals_res.scalars().all()

    access_map: Dict[str, PlanPortalAccess] = {}
    if plan:
        acc_res = await db.execute(select(PlanPortalAccess).filter(PlanPortalAccess.plan_id == plan.id))
        for acc in acc_res.scalars().all():
            access_map[acc.portal_id] = acc

    conn_res = await db.execute(
        select(UserPlatformConnection).filter(UserPlatformConnection.user_id == user.id)
    )
    conn_map: Dict[str, UserPlatformConnection] = {c.portal_id: c for c in conn_res.scalars().all()}

    # Count per-portal Master Profile matched jobs for this user
    counts_by_portal_id: Dict[str, int] = {}
    counts_by_platform_lower: Dict[str, int] = {}
    match_count_rows = (
        await db.execute(
            select(JobListing.portal_id, func.lower(JobListing.platform), func.count(UserJobMatch.id))
            .join(UserJobMatch, UserJobMatch.job_id == JobListing.id)
            .filter(UserJobMatch.user_id == user.id)
            .group_by(JobListing.portal_id, func.lower(JobListing.platform))
        )
    ).all()
    for pid_val, plat_lower, cnt in match_count_rows:
        if pid_val:
            counts_by_portal_id[pid_val] = counts_by_portal_id.get(pid_val, 0) + int(cnt)
        if plat_lower:
            counts_by_platform_lower[plat_lower] = counts_by_platform_lower.get(plat_lower, 0) + int(cnt)

    portal_items: List[Dict[str, Any]] = []
    for p in portals:
        flag_key = p.feature_flag_key
        ovr = overrides.get(flag_key) if flag_key else None
        acc = access_map.get(p.id)
        conn = conn_map.get(p.id)

        if not p.is_enabled:
            has_access = False
            locked_reason = "Disabled globally by platform administrator"
        elif ovr is not None:
            has_access = bool(ovr.is_enabled)
            locked_reason = None if has_access else (ovr.reason or "Disabled by admin override")
        elif flag_key and flag_key in effective_flags and not effective_flags[flag_key]["enabled"]:
            has_access = False
            req_tier = effective_flags[flag_key]["min_tier_level"]
            locked_reason = f"Requires Tier {req_tier}+ plan"
        elif acc is not None:
            has_access = bool(acc.can_scrape or acc.can_auto_apply or acc.can_sync_profile)
            locked_reason = None if has_access else f"Requires Tier {p.min_tier_level}+ plan"
        else:
            has_access = tier_level >= p.min_tier_level
            locked_reason = None if has_access else f"Requires Tier {p.min_tier_level}+ plan"

        is_public = p.auth_type == "public_ats"
        is_connected = bool(has_access and (is_public or (conn and conn.is_connected)))

        can_scrape = bool(
            has_access
            and p.supports_scraping
            and (acc.can_scrape if acc is not None else tier_level >= p.min_tier_level)
        )
        can_auto_apply = bool(
            has_access
            and p.supports_auto_apply
            and (effective_flags.get("auto_apply", {}).get("enabled", True) or (ovr is not None and ovr.is_enabled))
            and (acc.can_auto_apply if acc is not None else (bool(plan and plan.auto_apply_enabled) and tier_level >= p.min_tier_level))
        )
        can_sync_profile = bool(
            has_access
            and p.supports_profile_sync
            and (effective_flags.get("portal_profile_sync", {}).get("enabled", True) or (ovr is not None and ovr.is_enabled))
            and (acc.can_sync_profile if acc is not None else (bool(plan and plan.portal_sync_enabled) and tier_level >= p.min_tier_level))
        )

        portal_match_count = (
            counts_by_portal_id.get(p.id)
            or counts_by_platform_lower.get(p.platform_key.lower())
            or counts_by_platform_lower.get(p.name.lower())
            or 0
        )

        portal_items.append({
            "id": conn.id if conn else p.id,
            "portal_id": p.id,
            "platform_key": p.platform_key,
            "name": p.name,
            "auth_type": p.auth_type,
            "domains": p.domains or [],
            "auth_cookie_names": p.auth_cookie_names or [],
            "login_url": p.login_url,
            "min_tier_level": p.min_tier_level,
            "feature_flag_key": flag_key,
            "is_enabled": p.is_enabled,
            "has_access": has_access,
            "locked_reason": locked_reason,
            "can_scrape": can_scrape,
            "can_auto_apply": can_auto_apply,
            "can_sync_profile": can_sync_profile,
            "supports_scraping": p.supports_scraping,
            "supports_auto_apply": p.supports_auto_apply,
            "supports_profile_sync": p.supports_profile_sync,
            "is_connected": is_connected,
            "matched_jobs_count": portal_match_count,
            "profile_sync_status": (
                "24/7 Cloud Ready"
                if (is_public and has_access)
                else (conn.profile_sync_status if conn else ("locked" if not has_access else "disconnected"))
            ),
            "last_synced_at": conn.last_verified_at.isoformat() if conn and conn.last_verified_at else None,
            "last_profile_synced_at": conn.last_profile_synced_at.isoformat() if conn and conn.last_profile_synced_at else None,
            "last_error": conn.last_error if conn else None,
        })

    return {
        "plan": {
            "id": plan.id if plan else None,
            "plan_key": plan.plan_key if plan else "free",
            "name": plan.name if plan else "Free Starter",
            "tier_level": tier_level,
            "max_connected_portals": plan.max_connected_portals if plan else 4,
            "max_daily_applications": plan.max_daily_applications if plan else 5,
            "daemon_interval_hours": plan.daemon_interval_hours if plan else 12,
            "auto_apply_enabled": bool(plan.auto_apply_enabled) if plan else False,
            "portal_sync_enabled": bool(plan.portal_sync_enabled) if plan else False,
        },
        "flags": effective_flags,
        "portals": portal_items,
    }


def user_has_feature(entitlements: Dict[str, Any], flag_key: str, default: bool = False) -> bool:
    flag = entitlements.get("flags", {}).get(flag_key)
    if flag is None:
        return default
    return bool(flag.get("enabled", default))


def get_allowed_scrape_portals(entitlements: Dict[str, Any]) -> List[str]:
    return [
        p["platform_key"]
        for p in entitlements.get("portals", [])
        if p.get("has_access")
        and p.get("can_scrape")
        and (p.get("auth_type") == "public_ats" or p.get("is_connected"))
    ]
