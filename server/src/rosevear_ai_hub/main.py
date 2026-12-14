"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from rosevear_ai_hub import __version__
from rosevear_ai_hub.api.acceptance444 import router as acceptance444_router
from rosevear_ai_hub.api.alexa_consent372 import router as alexa_consent372_router
from rosevear_ai_hub.api.apple_matter373 import router as apple_matter373_router
from rosevear_ai_hub.api.audit import router as audit_router
from rosevear_ai_hub.api.automation_sequencing376 import router as automation_sequencing376_router
from rosevear_ai_hub.api.automations import router as automations_router
from rosevear_ai_hub.api.backup_inventory import router as backup_inventory_router
from rosevear_ai_hub.api.boot_sequence381 import router as boot_sequence381_router
from rosevear_ai_hub.api.business import router as business_router
from rosevear_ai_hub.api.camera_compatibility import router as camera_compatibility_router
from rosevear_ai_hub.api.camera_import_assurance import router as camera_import_assurance_router
from rosevear_ai_hub.api.camera_import_reconciliation import (
    router as camera_import_reconciliation_router,
)
from rosevear_ai_hub.api.camera_inventory_import import router as camera_inventory_import_router
from rosevear_ai_hub.api.camera_reliability375 import router as camera_reliability375_router
from rosevear_ai_hub.api.camera_reviews import router as camera_reviews_router
from rosevear_ai_hub.api.camera_wall import router as camera_wall_router
from rosevear_ai_hub.api.cameras import router as cameras_router
from rosevear_ai_hub.api.campaign387 import router as campaign387_router
from rosevear_ai_hub.api.chat import router as chat_router
from rosevear_ai_hub.api.confirmations import router as confirmations_router
from rosevear_ai_hub.api.device_discovery import router as device_discovery_router
from rosevear_ai_hub.api.device_registry import router as device_registry_router
from rosevear_ai_hub.api.family_calendar379 import router as family_calendar379_router
from rosevear_ai_hub.api.frigate import router as frigate_router
from rosevear_ai_hub.api.global_search import router as global_search_router
from rosevear_ai_hub.api.governance384 import router as governance384_router
from rosevear_ai_hub.api.grocery378 import router as grocery378_router
from rosevear_ai_hub.api.home_assistant import router as home_assistant_router
from rosevear_ai_hub.api.home_assistant_controls import router as home_assistant_controls_router
from rosevear_ai_hub.api.home_assistant_scenes import router as home_assistant_scenes_router
from rosevear_ai_hub.api.home_inventory369 import router as home_inventory369_router
from rosevear_ai_hub.api.integration_v1 import router as integration_v1_router
from rosevear_ai_hub.api.it_operations385 import router as it_operations385_router
from rosevear_ai_hub.api.knowledge import router as knowledge_router
from rosevear_ai_hub.api.knowledge_admin import router as knowledge_admin_router
from rosevear_ai_hub.api.knowledge_reviews import router as knowledge_reviews_router
from rosevear_ai_hub.api.live_sources367 import router as live_sources367_router
from rosevear_ai_hub.api.maintenance_actions import router as maintenance_actions_router
from rosevear_ai_hub.api.master_acceptance389 import router as master_acceptance389_router
from rosevear_ai_hub.api.master_shell_continuity335 import (
    router as master_shell_continuity335_router,
)
from rosevear_ai_hub.api.master_shell_corrective329 import (
    router as master_shell_corrective329_router,
)
from rosevear_ai_hub.api.master_shell_disposition340 import (
    router as master_shell_disposition340_router,
)
from rosevear_ai_hub.api.master_shell_escalation337 import (
    router as master_shell_escalation337_router,
)
from rosevear_ai_hub.api.master_shell_followup344 import (
    router as master_shell_followup344_router,
)
from rosevear_ai_hub.api.master_shell_incident338 import (
    router as master_shell_incident338_router,
)
from rosevear_ai_hub.api.master_shell_issuance331 import (
    router as master_shell_issuance331_router,
)
from rosevear_ai_hub.api.master_shell_mailbox346 import (
    router as master_shell_mailbox346_router,
)
from rosevear_ai_hub.api.master_shell_policy345 import (
    router as master_shell_policy345_router,
)
from rosevear_ai_hub.api.master_shell_readiness330 import (
    router as master_shell_readiness330_router,
)
from rosevear_ai_hub.api.master_shell_reconciliation343 import (
    router as master_shell_reconciliation343_router,
)
from rosevear_ai_hub.api.master_shell_remediation339 import (
    router as master_shell_remediation339_router,
)
from rosevear_ai_hub.api.master_shell_renewal334 import (
    router as master_shell_renewal334_router,
)
from rosevear_ai_hub.api.master_shell_renewal342 import (
    router as master_shell_renewal342_router,
)
from rosevear_ai_hub.api.master_shell_shutdown333 import (
    router as master_shell_shutdown333_router,
)
from rosevear_ai_hub.api.master_shell_stability336 import (
    router as master_shell_stability336_router,
)
from rosevear_ai_hub.api.master_shell_stability341 import (
    router as master_shell_stability341_router,
)
from rosevear_ai_hub.api.master_shell_transport348 import (
    router as master_shell_transport348_router,
)
from rosevear_ai_hub.api.master_shell_witness332 import (
    router as master_shell_witness332_router,
)
from rosevear_ai_hub.api.mqtt import router as mqtt_router
from rosevear_ai_hub.api.network_trust368 import router as network_trust368_router
from rosevear_ai_hub.api.notifications import router as notifications_router
from rosevear_ai_hub.api.ollama import router as ollama_router
from rosevear_ai_hub.api.private_helper380 import router as private_helper380_router
from rosevear_ai_hub.api.profiles import router as profiles_router
from rosevear_ai_hub.api.providers import router as providers_router
from rosevear_ai_hub.api.release_update_control import router as release_update_control_router
from rosevear_ai_hub.api.resources import router as resources_router
from rosevear_ai_hub.api.runtime_drift390 import router as runtime_drift390_router
from rosevear_ai_hub.api.runtime_resilience391 import router as runtime_resilience391_router
from rosevear_ai_hub.api.secrets import router as secrets_router
from rosevear_ai_hub.api.security_custody382 import router as security_custody382_router
from rosevear_ai_hub.api.security_posture import router as security_posture_router
from rosevear_ai_hub.api.server_shell349 import router as server_shell349_router
from rosevear_ai_hub.api.server_shell350 import router as server_shell350_router
from rosevear_ai_hub.api.server_shell351 import router as server_shell351_router
from rosevear_ai_hub.api.server_shell352 import router as server_shell352_router
from rosevear_ai_hub.api.server_shell353 import router as server_shell353_router
from rosevear_ai_hub.api.server_shell354 import router as server_shell354_router
from rosevear_ai_hub.api.server_shell355 import router as server_shell355_router
from rosevear_ai_hub.api.server_shell361 import router as server_shell361_router
from rosevear_ai_hub.api.server_shell362 import router as server_shell362_router
from rosevear_ai_hub.api.server_shell363 import router as server_shell363_router
from rosevear_ai_hub.api.server_shell364 import router as server_shell364_router
from rosevear_ai_hub.api.server_shell365 import router as server_shell365_router
from rosevear_ai_hub.api.smartthings374 import router as smartthings374_router
from rosevear_ai_hub.api.speech import router as speech_router
from rosevear_ai_hub.api.sysop_history366 import router as sysop_history366_router
from rosevear_ai_hub.api.sysop_telemetry423 import router as sysop_telemetry423_router
from rosevear_ai_hub.api.tools import router as tools_router
from rosevear_ai_hub.api.tts import router as tts_router
from rosevear_ai_hub.api.voice import router as voice_router
from rosevear_ai_hub.api.workshop import router as workshop_router
from rosevear_ai_hub.api.workshop_enrollment371 import router as workshop_enrollment371_router
from rosevear_ai_hub.api.workshop_gateway370 import router as workshop_gateway370_router
from rosevear_ai_hub.api.workshop_jobs import router as workshop_jobs_router
from rosevear_ai_hub.api.workshop_maintenance import router as workshop_maintenance_router
from rosevear_ai_hub.api.workshop_process377 import router as workshop_process377_router
from rosevear_ai_hub.api.workshop_sample392 import router as workshop_sample392_router
from rosevear_ai_hub.auth import require_authenticated, require_roles
from rosevear_ai_hub.auth import router as auth_router
from rosevear_ai_hub.automation_runtime import AutomationEventRuntime
from rosevear_ai_hub.camera_runtime import reconcile_camera_streams
from rosevear_ai_hub.config import get_settings
from rosevear_ai_hub.logging import configure_logging
from rosevear_ai_hub.master_shell_monitor304 import PersistentReeMonitor304
from rosevear_ai_hub.release_identity389 import loaded_identity389
from rosevear_ai_hub.schemas import HealthResponse, VersionResponse


@asynccontextmanager
async def _lifespan(application: FastAPI):
    runtime = AutomationEventRuntime()
    application.state.automation_event_runtime = runtime
    # No cross-host automation migration or network publishing: this sampler
    # runs only on Ree's original Windows server when explicitly enabled.
    monitor = PersistentReeMonitor304()
    application.state.master_shell_uptime303 = monitor
    try:
        await monitor.start()
        await runtime.start()
        reconcile_camera_streams()
        yield
    finally:
        await runtime.stop()
        await monitor.stop()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        # Do not publish a map of internal home/business write APIs to browsers.
        # Programmatic local schema generation remains available via app.openapi().
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=_lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Accept", "Content-Type"],
        expose_headers=["X-Generation-ID"],
    )

    @application.middleware("http")
    async def security_response_headers(request: Request, call_next):
        # No client-side caching of private data or authenticated API responses.
        # Leave static PWA assets to their existing service-worker policy.
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        path = request.url.path
        if path in {
            "/api",
            "/internal",
            "/",
            "/index.html",
            "/release-identity-389",
        } or path.startswith(("/api/", "/internal/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    logger = logging.getLogger(__name__)
    logger.info("application configured")

    @application.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=settings.app_name,
            environment=settings.app_env,
        )

    @application.get("/version", response_model=VersionResponse, tags=["system"])
    def version() -> VersionResponse:
        return VersionResponse(
            service=settings.app_name,
            version=__version__,
            environment=settings.app_env,
        )

    @application.get("/release-identity-389")
    def release_identity389(request: Request, response: Response) -> dict[str, object]:
        if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
            raise HTTPException(404, "Not found")
        response.headers["Cache-Control"] = "no-store"
        return loaded_identity389()

    application.include_router(auth_router)
    application.include_router(backup_inventory_router)
    application.include_router(security_posture_router)
    application.include_router(acceptance444_router)
    application.include_router(security_custody382_router)
    application.include_router(master_shell_corrective329_router)
    application.include_router(master_shell_readiness330_router)
    application.include_router(master_shell_issuance331_router)
    application.include_router(master_shell_witness332_router)
    application.include_router(master_shell_shutdown333_router)
    application.include_router(master_shell_renewal334_router)
    application.include_router(master_shell_continuity335_router)
    application.include_router(master_shell_stability336_router)
    application.include_router(master_shell_escalation337_router)
    application.include_router(master_shell_incident338_router)
    application.include_router(master_shell_remediation339_router)
    application.include_router(master_shell_disposition340_router)
    application.include_router(master_shell_stability341_router)
    application.include_router(master_shell_renewal342_router)
    application.include_router(master_shell_reconciliation343_router)
    application.include_router(master_shell_followup344_router)
    application.include_router(master_shell_policy345_router)
    application.include_router(master_shell_mailbox346_router)
    application.include_router(master_shell_transport348_router)
    application.include_router(server_shell349_router)
    application.include_router(server_shell350_router)
    application.include_router(server_shell351_router)
    application.include_router(server_shell352_router)
    application.include_router(server_shell353_router)
    application.include_router(server_shell354_router)
    application.include_router(server_shell355_router)
    application.include_router(server_shell361_router)
    application.include_router(server_shell362_router)
    application.include_router(server_shell363_router)
    application.include_router(server_shell364_router)
    application.include_router(server_shell365_router)
    application.include_router(sysop_history366_router)
    application.include_router(governance384_router)
    application.include_router(campaign387_router)
    application.include_router(runtime_drift390_router)
    application.include_router(runtime_resilience391_router)
    application.include_router(master_acceptance389_router)
    application.include_router(it_operations385_router)
    application.include_router(live_sources367_router)
    application.include_router(sysop_telemetry423_router)
    application.include_router(global_search_router)
    application.include_router(grocery378_router)
    application.include_router(boot_sequence381_router)
    application.include_router(private_helper380_router)
    application.include_router(family_calendar379_router)
    # QL-243: default-off, nonproduction-only, authenticated GET health metadata.
    application.include_router(integration_v1_router)
    application.include_router(
        resources_router,
        dependencies=[Depends(require_roles("owner", "administrator"))],
    )
    application.include_router(
        release_update_control_router,
        dependencies=[Depends(require_roles("owner", "administrator"))],
    )
    application.include_router(cameras_router)
    application.include_router(camera_wall_router)
    application.include_router(camera_compatibility_router)
    application.include_router(camera_inventory_import_router)
    application.include_router(camera_import_assurance_router)
    application.include_router(camera_import_reconciliation_router)
    application.include_router(frigate_router)
    application.include_router(camera_reviews_router)
    application.include_router(camera_reliability375_router)
    application.include_router(device_registry_router)
    application.include_router(device_discovery_router)
    application.include_router(network_trust368_router)
    application.include_router(home_inventory369_router)
    application.include_router(alexa_consent372_router)
    application.include_router(apple_matter373_router)
    application.include_router(smartthings374_router)
    application.include_router(workshop_gateway370_router)
    application.include_router(workshop_process377_router)
    application.include_router(workshop_sample392_router)
    application.include_router(workshop_enrollment371_router)
    application.include_router(workshop_router, dependencies=[Depends(require_authenticated)])
    application.include_router(workshop_jobs_router, dependencies=[Depends(require_authenticated)])
    application.include_router(
        maintenance_actions_router, dependencies=[Depends(require_authenticated)]
    )
    application.include_router(
        workshop_maintenance_router, dependencies=[Depends(require_authenticated)]
    )
    application.include_router(audit_router)
    application.include_router(notifications_router)
    application.include_router(automations_router, dependencies=[Depends(require_authenticated)])
    application.include_router(
        automation_sequencing376_router, dependencies=[Depends(require_authenticated)]
    )
    protected = [Depends(require_authenticated)]
    application.include_router(ollama_router, dependencies=protected)
    application.include_router(providers_router, dependencies=protected)
    application.include_router(profiles_router, dependencies=protected)
    application.include_router(home_assistant_router, dependencies=protected)
    application.include_router(home_assistant_controls_router, dependencies=protected)
    application.include_router(home_assistant_scenes_router, dependencies=protected)
    application.include_router(mqtt_router, dependencies=protected)
    application.include_router(business_router, dependencies=protected)
    application.include_router(secrets_router, dependencies=protected)
    application.include_router(
        speech_router,
        dependencies=[Depends(require_roles("owner", "administrator", "household_user"))],
    )
    application.include_router(
        tts_router,
        dependencies=[Depends(require_roles("owner", "administrator", "household_user"))],
    )
    application.include_router(voice_router)
    application.include_router(tools_router, dependencies=protected)
    application.include_router(chat_router, dependencies=protected)
    application.include_router(confirmations_router, dependencies=protected)
    application.include_router(knowledge_router, dependencies=protected)
    application.include_router(knowledge_reviews_router)
    application.include_router(knowledge_admin_router, dependencies=protected)
    # The production frontend is served from the SAME origin as authenticated APIs.
    # Tailscale Serve terminates HTTPS and proxies ONLY to loopback API port 8765.
    # StaticFiles is mounted last to avoid shadowing API and health routes.
    web_dist = settings.remote_web_dist_dir.resolve()
    if settings.remote_web_enabled and (web_dist / "index.html").is_file():
        application.mount(
            "/",
            StaticFiles(directory=str(web_dist), html=True),
            name="production-web",
        )
    return application


app = create_app()
