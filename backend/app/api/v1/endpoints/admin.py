from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.core.auth import require_admin
from backend.app.core.database import get_db
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import (
    FeatureFlag,
    PlanPortalAccess,
    PortalCatalog,
    SubscriptionPlan,
    User,
    UserFeatureOverride,
)

router = APIRouter()


@router.get("/overview")
async def admin_overview(
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    plans = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.tier_level.asc()))).scalars().all()
    portals = (await db.execute(select(PortalCatalog).order_by(PortalCatalog.sort_order.asc(), PortalCatalog.name.asc()))).scalars().all()
    flags = (await db.execute(select(FeatureFlag).order_by(FeatureFlag.flag_key.asc()))).scalars().all()
    access_rows = (await db.execute(select(PlanPortalAccess))).scalars().all()
    users = (await db.execute(select(User).order_by(User.created_at.asc()))).scalars().all()
    profiles = (await db.execute(select(CandidateProfile))).scalars().all()
    overrides = (await db.execute(select(UserFeatureOverride))).scalars().all()

    profile_by_uid = {p.user_id: p for p in profiles if p.user_id}
    plan_by_id = {pl.id: pl for pl in plans}
    ovr_by_uid: Dict[str, list] = {}
    for ovr in overrides:
        ovr_by_uid.setdefault(ovr.user_id, []).append({
            "flag_key": ovr.flag_key,
            "is_enabled": ovr.is_enabled,
            "reason": ovr.reason,
        })

    return {
        "plans": [
            {
                "id": pl.id,
                "plan_key": pl.plan_key,
                "name": pl.name,
                "tier_level": pl.tier_level,
                "max_connected_portals": pl.max_connected_portals,
                "max_daily_applications": pl.max_daily_applications,
                "daemon_interval_hours": pl.daemon_interval_hours,
                "auto_apply_enabled": pl.auto_apply_enabled,
                "portal_sync_enabled": pl.portal_sync_enabled,
                "monthly_price_cents": pl.monthly_price_cents,
            }
            for pl in plans
        ],
        "portals": [
            {
                "id": pt.id,
                "platform_key": pt.platform_key,
                "name": pt.name,
                "auth_type": pt.auth_type,
                "domains": pt.domains or [],
                "auth_cookie_names": pt.auth_cookie_names or [],
                "login_url": pt.login_url,
                "min_tier_level": pt.min_tier_level,
                "feature_flag_key": pt.feature_flag_key,
                "supports_scraping": pt.supports_scraping,
                "supports_auto_apply": pt.supports_auto_apply,
                "supports_profile_sync": pt.supports_profile_sync,
                "is_enabled": pt.is_enabled,
                "sort_order": pt.sort_order,
            }
            for pt in portals
        ],
        "feature_flags": [
            {
                "id": fl.id,
                "flag_key": fl.flag_key,
                "description": fl.description,
                "default_enabled": fl.default_enabled,
                "min_tier_level": fl.min_tier_level,
                "rollout_percentage": fl.rollout_percentage,
            }
            for fl in flags
        ],
        "plan_portal_access": [
            {
                "id": acc.id,
                "plan_id": acc.plan_id,
                "portal_id": acc.portal_id,
                "can_scrape": acc.can_scrape,
                "can_auto_apply": acc.can_auto_apply,
                "can_sync_profile": acc.can_sync_profile,
            }
            for acc in access_rows
        ],
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "plan_id": u.plan_id,
                "plan_key": plan_by_id[u.plan_id].plan_key if u.plan_id in plan_by_id else "free",
                "is_active": u.is_active,
                "full_name": profile_by_uid[u.id].full_name if u.id in profile_by_uid else None,
                "headline": profile_by_uid[u.id].headline if u.id in profile_by_uid else None,
                "overrides": ovr_by_uid.get(u.id, []),
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
    }


@router.post("/portals")
async def upsert_portal(
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    pkey = str(payload.get("platform_key") or "").strip().lower()
    name = str(payload.get("name") or "").strip()
    if not pkey or not name:
        raise HTTPException(status_code=400, detail="platform_key and name are required.")

    res = await db.execute(select(PortalCatalog).filter(PortalCatalog.platform_key == pkey))
    portal = res.scalars().first()
    flag_key = str(payload.get("feature_flag_key") or f"portal.{pkey}").strip()
    min_tier = int(payload.get("min_tier_level", 1))

    if not portal:
        portal = PortalCatalog(
            platform_key=pkey,
            name=name,
            auth_type=str(payload.get("auth_type") or "session_cookie"),
            domains=payload.get("domains") or [],
            auth_cookie_names=payload.get("auth_cookie_names") or [],
            login_url=payload.get("login_url"),
            min_tier_level=min_tier,
            feature_flag_key=flag_key,
            supports_scraping=bool(payload.get("supports_scraping", True)),
            supports_auto_apply=bool(payload.get("supports_auto_apply", False)),
            supports_profile_sync=bool(payload.get("supports_profile_sync", False)),
            is_enabled=bool(payload.get("is_enabled", True)),
            sort_order=int(payload.get("sort_order", 50)),
        )
        db.add(portal)
        await db.flush()
    else:
        for field in (
            "name",
            "auth_type",
            "domains",
            "auth_cookie_names",
            "login_url",
            "min_tier_level",
            "feature_flag_key",
            "supports_scraping",
            "supports_auto_apply",
            "supports_profile_sync",
            "is_enabled",
            "sort_order",
        ):
            if field in payload:
                setattr(portal, field, payload[field])

    # Ensure FeatureFlag exists and syncs cleanly
    flag_res = await db.execute(select(FeatureFlag).filter(FeatureFlag.flag_key == flag_key))
    flag = flag_res.scalars().first()
    if not flag:
        db.add(
            FeatureFlag(
                flag_key=flag_key,
                description=f"Access to {name} portal",
                default_enabled=bool(portal.is_enabled),
                min_tier_level=int(portal.min_tier_level),
            )
        )
    else:
        flag.min_tier_level = int(portal.min_tier_level)
        flag.default_enabled = bool(portal.is_enabled)

    # Ensure PlanPortalAccess rows exist for all plans
    plans = (await db.execute(select(SubscriptionPlan))).scalars().all()
    for pl in plans:
        acc_res = await db.execute(
            select(PlanPortalAccess).filter(
                PlanPortalAccess.plan_id == pl.id,
                PlanPortalAccess.portal_id == portal.id,
            )
        )
        if not acc_res.scalars().first():
            tier_ok = pl.tier_level >= portal.min_tier_level
            db.add(
                PlanPortalAccess(
                    plan_id=pl.id,
                    portal_id=portal.id,
                    can_scrape=bool(tier_ok and portal.supports_scraping),
                    can_auto_apply=bool(tier_ok and pl.auto_apply_enabled and portal.supports_auto_apply),
                    can_sync_profile=bool(tier_ok and pl.portal_sync_enabled and portal.supports_profile_sync),
                )
            )

    await db.commit()
    await db.refresh(portal)
    return {"success": True, "portal": portal}


@router.patch("/portals/{portal_id}")
async def update_portal(
    portal_id: str,
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(PortalCatalog).filter(PortalCatalog.id == portal_id))
    portal = res.scalars().first()
    if not portal:
        raise HTTPException(status_code=404, detail="Portal not found.")

    for field in (
        "name",
        "auth_type",
        "domains",
        "auth_cookie_names",
        "login_url",
        "min_tier_level",
        "supports_scraping",
        "supports_auto_apply",
        "supports_profile_sync",
        "is_enabled",
        "sort_order",
    ):
        if field in payload:
            setattr(portal, field, payload[field])

    if portal.feature_flag_key:
        flag_res = await db.execute(select(FeatureFlag).filter(FeatureFlag.flag_key == portal.feature_flag_key))
        flag = flag_res.scalars().first()
        if flag:
            if "min_tier_level" in payload:
                flag.min_tier_level = int(payload["min_tier_level"])
            if "is_enabled" in payload:
                flag.default_enabled = bool(payload["is_enabled"])

    await db.commit()
    await db.refresh(portal)
    return {"success": True, "portal": portal}


@router.post("/plans/{plan_id}/portals")
async def update_plan_portal_matrix(
    plan_id: str,
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    portal_id = str(payload.get("portal_id") or "")
    if not portal_id:
        raise HTTPException(status_code=400, detail="portal_id is required.")

    res = await db.execute(
        select(PlanPortalAccess).filter(
            PlanPortalAccess.plan_id == plan_id,
            PlanPortalAccess.portal_id == portal_id,
        )
    )
    acc = res.scalars().first()
    if not acc:
        acc = PlanPortalAccess(plan_id=plan_id, portal_id=portal_id)
        db.add(acc)

    for k in ("can_scrape", "can_auto_apply", "can_sync_profile"):
        if k in payload:
            setattr(acc, k, bool(payload[k]))

    await db.commit()
    await db.refresh(acc)
    return {"success": True, "access": acc}


@router.post("/feature-flags")
async def upsert_feature_flag(
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    flag_key = str(payload.get("flag_key") or "").strip()
    if not flag_key:
        raise HTTPException(status_code=400, detail="flag_key is required.")

    res = await db.execute(select(FeatureFlag).filter(FeatureFlag.flag_key == flag_key))
    flag = res.scalars().first()
    if not flag:
        flag = FeatureFlag(
            flag_key=flag_key,
            description=payload.get("description") or flag_key,
            default_enabled=bool(payload.get("default_enabled", False)),
            min_tier_level=int(payload.get("min_tier_level", 1)),
            rollout_percentage=int(payload.get("rollout_percentage", 100)),
        )
        db.add(flag)
    else:
        for k in ("description", "default_enabled", "min_tier_level", "rollout_percentage"):
            if k in payload:
                setattr(flag, k, payload[k])

    await db.commit()
    await db.refresh(flag)
    return {"success": True, "flag": flag}


@router.post("/users/{user_id}/plan")
async def update_user_plan(
    user_id: str,
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    u_res = await db.execute(select(User).filter(User.id == user_id))
    target_user = u_res.scalars().first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")

    if "plan_id" in payload:
        target_user.plan_id = str(payload["plan_id"])
    elif "plan_key" in payload:
        pl_res = await db.execute(select(SubscriptionPlan).filter(SubscriptionPlan.plan_key == str(payload["plan_key"])))
        plan = pl_res.scalars().first()
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found.")
        target_user.plan_id = plan.id

    if "role" in payload and payload["role"] in ("user", "admin"):
        target_user.role = payload["role"]
    if "is_active" in payload:
        target_user.is_active = bool(payload["is_active"])

    await db.commit()
    return {"success": True}


@router.post("/users/{user_id}/overrides")
async def set_user_feature_override(
    user_id: str,
    payload: Dict[str, Any],
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    flag_key = str(payload.get("flag_key") or "").strip()
    if not flag_key:
        raise HTTPException(status_code=400, detail="flag_key is required.")

    remove = bool(payload.get("remove", False))
    res = await db.execute(
        select(UserFeatureOverride).filter(
            UserFeatureOverride.user_id == user_id,
            UserFeatureOverride.flag_key == flag_key,
        )
    )
    existing = res.scalars().first()
    if remove:
        if existing:
            await db.delete(existing)
            await db.commit()
        return {"success": True, "removed": True}

    is_enabled = bool(payload.get("is_enabled", True))
    reason = str(payload.get("reason") or "Admin override")
    if not existing:
        existing = UserFeatureOverride(
            user_id=user_id,
            flag_key=flag_key,
            is_enabled=is_enabled,
            reason=reason,
        )
        db.add(existing)
    else:
        existing.is_enabled = is_enabled
        existing.reason = reason

    await db.commit()
    return {"success": True, "flag_key": flag_key, "is_enabled": is_enabled}
