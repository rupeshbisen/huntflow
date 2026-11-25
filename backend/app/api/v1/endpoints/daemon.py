from typing import Optional
from fastapi import APIRouter
from backend.app.scheduler.autonomous_daemon import autonomous_daemon

router = APIRouter()

@router.get("/status")
async def get_daemon_status():
    return autonomous_daemon.get_status()

@router.post("/trigger")
async def trigger_daemon_cycle(review_mode: Optional[bool] = None):
    result = await autonomous_daemon.trigger_cycle_now(review_mode=review_mode)
    return {
        "success": True,
        "message": "Autonomous hunting cycle triggered successfully.",
        "result": result
    }

@router.post("/toggle")
async def toggle_daemon(enable: bool):
    if enable:
        autonomous_daemon.start()
    else:
        autonomous_daemon.stop()
    return {"success": True, "daemon_running": autonomous_daemon.is_running}
