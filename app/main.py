"""FastAPI service for calculating required shipping boxes."""

from typing import List

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import load_boxes
from app.exceptions import DuplicatePackageIdError, UnpackablePackageError
from app.models import Box, PackResponse, Package, PackedBox
from app.packer import pack_packages

app = FastAPI(
    title="Shipping Box Packing Service",
    description="Returns how many shipping boxes are needed for a list of packages.",
    version="1.0.0",
)

BOX_CATALOGUE: List[Box] = load_boxes()


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    messages = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []))
        msg = err.get("msg", "Invalid value")
        messages.append(f"{loc}: {msg}" if loc else msg)
    return JSONResponse(
        status_code=422,
        content={"error": "validation_error", "detail": "; ".join(messages)},
    )


@app.exception_handler(DuplicatePackageIdError)
async def handle_duplicate_id_error(request: Request, exc: DuplicatePackageIdError):
    return JSONResponse(
        status_code=422,
        content={"error": "duplicate_package_ids", "detail": str(exc)},
    )


@app.exception_handler(UnpackablePackageError)
async def handle_unpackable_error(request: Request, exc: UnpackablePackageError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "unpackable_packages",
            "detail": str(exc),
            "unpackable_packages": exc.unpackable_items,
        },
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/boxes", response_model=List[Box])
def list_boxes():
    return BOX_CATALOGUE


@app.post("/pack", response_model=PackResponse)
def pack(packages: List[Package]):
    packed_boxes = pack_packages(packages, BOX_CATALOGUE)
    results = [
        PackedBox(
            box_type=open_box.box.name,
            package_ids=[pkg.id for pkg in open_box.packages],
            total_weight=round(open_box.total_weight, 4),
            max_weight=open_box.box.max_weight,
        )
        for open_box in packed_boxes
    ]
    return PackResponse(box_count=len(results), boxes=results)
