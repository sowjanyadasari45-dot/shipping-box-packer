"""FastAPI HTTP service exposing the shipping box packing endpoint."""

from typing import List, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import load_box_catalogue
from app.exceptions import DuplicatePackageIdError, UnpackablePackagesError
from app.models import (
    BoxSpec,
    BoxType,
    ErrorResponse,
    PackResponse,
    PackageInput,
    PackedBoxResponse,
    UnpackableErrorResponse,
)
from app.packer import pack_packages


def create_app(catalogue: Optional[List[BoxType]] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    box_catalogue = list(catalogue) if catalogue is not None else load_box_catalogue()

    app = FastAPI(
        title="Shipping Box Packing Service",
        description=(
            "Calculates how many shipping boxes from the configured catalogue are "
            "needed to ship a list of packages."
        ),
        version="1.0.0",
    )

    app.state.box_catalogue = box_catalogue

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = []
        for err in exc.errors():
            location = ".".join(str(part) for part in err.get("loc", []))
            message = err.get("msg", "Invalid value")
            errors.append("{0}: {1}".format(location, message) if location else message)
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "detail": "; ".join(errors) or "Invalid request payload.",
            },
        )

    @app.exception_handler(DuplicatePackageIdError)
    async def duplicate_id_exception_handler(
        request: Request, exc: DuplicatePackageIdError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": "duplicate_package_ids",
                "detail": str(exc),
            },
        )

    @app.exception_handler(UnpackablePackagesError)
    async def unpackable_exception_handler(
        request: Request, exc: UnpackablePackagesError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": "unpackable_packages",
                "detail": str(exc),
                "unpackable_packages": [item.to_dict() for item in exc.unpackable],
            },
        )

    @app.get("/health", summary="Health check")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/boxes", response_model=List[BoxSpec], summary="List available box types")
    def list_boxes() -> List[BoxSpec]:
        return [
            BoxSpec(
                name=box.name,
                width=box.width,
                height=box.height,
                length=box.length,
                maxWeight=box.max_weight,
            )
            for box in app.state.box_catalogue
        ]

    @app.post(
        "/pack",
        response_model=PackResponse,
        responses={
            422: {
                "model": UnpackableErrorResponse,
                "description": (
                    "Invalid request payload, duplicate package IDs, or one or more "
                    "packages cannot fit in any available shipping box."
                ),
            },
            500: {"model": ErrorResponse, "description": "Unexpected server error."},
        },
        summary="Calculate shipping boxes needed",
    )
    def pack(packages: List[PackageInput]) -> PackResponse:
        domain_packages = [pkg.to_domain() for pkg in packages]
        packed_boxes = pack_packages(domain_packages, app.state.box_catalogue)

        box_responses = [
            PackedBoxResponse(
                box_type=box.box_type.name,
                package_ids=[pkg.id for pkg in box.packages],
                total_weight=round(box.total_weight, 4),
                max_weight=box.box_type.max_weight,
            )
            for box in packed_boxes
        ]

        return PackResponse(box_count=len(box_responses), boxes=box_responses)

    return app


app = create_app()
