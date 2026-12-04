"""FastAPI application entrypoint for WaselCare modular monolith."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.events.bus import get_event_bus
from app.modules.cancer.events import register_cancer_event_handlers
from app.modules.caregivers.events import register_caregivers_event_handlers
from app.modules.condition_registry.events import register_condition_registry_event_handlers
from app.modules.coordination.events import register_coordination_event_handlers
from app.modules.diabetes.events import register_diabetes_event_handlers
from app.modules.medication.events import register_medication_event_handlers
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.shared.errors import ErrorCode, ErrorDetail, ErrorResponse, WaselCareError
from app.shared.ids import new_uuid
from app.workers.runner import register_ai_event_handlers

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    bus = get_event_bus()
    register_patient_core_event_handlers(bus)
    register_medication_event_handlers(bus)
    register_caregivers_event_handlers(bus)
    register_condition_registry_event_handlers(bus)
    register_coordination_event_handlers(bus)
    register_diabetes_event_handlers(bus)
    register_cancer_event_handlers(bus)
    register_ai_event_handlers(bus)
    logger.info("Starting %s in env=%s", settings.app_name, settings.app_env)
    yield


def create_app() -> FastAPI:
    """Construct and configure the WaselCare FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url=f"{settings.api_v1_prefix}/docs",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_request_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-Id") or f"req_{new_uuid().hex[:12]}"
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        return response

    @app.exception_handler(WaselCareError)
    async def handle_waselcare_error(request: Request, exc: WaselCareError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "req_unknown")
        payload = ErrorResponse(
            error=ErrorDetail(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                request_id=req_id,
            )
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "req_unknown")
        fields = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": str(err.get("msg", "")),
                "type": str(err.get("type", "")),
            }
            for err in exc.errors()
        ]
        payload = ErrorResponse(
            error=ErrorDetail(
                code=ErrorCode.SCHEMA_CONSTRAINT_FAILED,
                message="Request validation failed.",
                details={"fields": fields},
                request_id=req_id,
            )
        )
        return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
