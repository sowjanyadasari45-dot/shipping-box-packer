# Shipping Box Packing Service

A small **Python (FastAPI)** HTTP service that calculates how many shipping boxes from a fixed catalogue are needed to ship a given list of packages.

---

## Project Structure

```text
.
├── app/
│   ├── __init__.py
│   ├── config.py        # Loads and validates the box catalogue JSON
│   ├── exceptions.py    # Domain exceptions (unpackable items, duplicate IDs, config errors)
│   ├── main.py          # FastAPI app factory, error handlers, and HTTP routes
│   ├── models.py        # Pydantic request/response schemas and domain dataclasses
│   └── packer.py        # 3D guillotine free-space packing algorithm
├── data/
│   └── boxes.json       # Fixed shipping box catalogue (easy to inspect and edit)
├── tests/
│   ├── test_api.py      # HTTP endpoint integration tests
│   └── test_packer.py   # Unit tests for packing logic, edge cases, and catalogue loader
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
```

---

## Box Catalogue

Configured in [`data/boxes.json`](data/boxes.json) (override the path via the `BOX_CATALOGUE_PATH` environment variable):

| Box | width | height | length | maxWeight | Volume |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 150 | 150 | 150 | 1000 | 3,375,000 |
| B | 100 | 200 | 100 | 1000 | 2,000,000 |
| C | 300 | 400 | 300 | 3000 | 36,000,000 |

---

## Build, Run & Test

### Single-command run

```bash
pip install -r requirements.txt && uvicorn app.main:app --host 0.0.0.0 --port 8000
```

On Windows PowerShell:

```powershell
pip install -r requirements.txt; uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

### Running tests

```bash
pip install -r requirements-dev.txt
pytest
```

---

## API Contract

### `POST /pack`

Accepts a JSON array of packages:

```json
[
  { "id": 123, "width": 10, "height": 10, "length": 10, "weight": 5 },
  { "id": 125, "width": 5,  "height": 5,  "length": 10, "weight": 10 }
]
```

**`200 OK`** — returns the required box count and per-box breakdown:

```json
{
  "box_count": 1,
  "boxes": [
    {
      "box_type": "B",
      "package_ids": [123, 125],
      "total_weight": 15.0,
      "max_weight": 1000.0
    }
  ]
}
```

> Note: Box `B` (100 × 200 × 100 = 2,000,000) is chosen over Box `A` (150 × 150 × 150 = 3,375,000) during right-sizing because it has the smaller total volume.

**Empty input (`[]`)** — returns `200 OK`:

```json
{ "box_count": 0, "boxes": [] }
```

**Unpackable package(s)** — returns `422 Unprocessable Entity` listing every item that fits in no box along with the reason (dimensions, weight, or both):

```json
{
  "error": "unpackable_packages",
  "detail": "One or more packages cannot fit in any available shipping box: 2, 3",
  "unpackable_packages": [
    {
      "id": 2,
      "reason": "Dimensions (500.0x100.0x100.0) exceed every available box in all orientations."
    },
    {
      "id": 3,
      "reason": "Weight (5000.0) exceeds the maximum box capacity (3000.0)."
    }
  ]
}
```

**Validation errors** (missing fields, non-positive dimensions/weight, malformed JSON, non-list body, duplicate IDs) — return `422 Unprocessable Entity` with a consistent shape:

```json
{
  "error": "validation_error",
  "detail": "body.0.width: Input should be greater than 0"
}
```

### Other endpoints

- `GET /health` — returns `{"status": "ok"}`.
- `GET /boxes` — returns the currently loaded box catalogue.

---

## Packing Approach

Implemented in [`app/packer.py`](app/packer.py):

1. **Upfront validation**: Reject duplicate package IDs and verify that every package can fit alone in at least one box from the catalogue. All unpackable items are collected and reported together.
2. **First-Fit Decreasing (FFD)**: Sort packages descending by volume (tie-breakers: weight, largest dimension, ID).
3. **3D Guillotine Free-Space Heuristic**:
   - Each open box tracks remaining weight and a list of disjoint axis-aligned free cuboids (starting with the full box dimensions).
   - Packages may be rotated orthogonally (90°) in any of their unique axis-aligned orientations.
   - Placing a package chooses the smallest free cuboid that fits it (best-fit) and splits the leftover space into up to three **strictly disjoint** cuboids, giving the full cross-section to the axis with the largest remaining slack. This guarantees zero overlaps and avoids the false positives of volume-only checks.
4. **Minimize box count**: When a new box must be opened, the largest available box that can hold the package is opened so subsequent items can share it.
5. **Right-sizing pass**: After all items are placed, each box is downsized to the smallest catalogue box (by volume) that still holds all of its assigned packages.

---

## Assumptions

- **Units**: Package dimensions/weight and box dimensions/maxWeight use consistent units (no unit conversion is performed).
- **Multiple items per box**: Supported, subject to both geometric non-overlap and total weight capacity.
- **Rotation**: Packages are rigid cuboids that can be rotated orthogonally by 90° along any axis (no "this side up" constraint).
- **No padding / wall thickness**: Box dimensions represent usable internal dimensions, and zero clearance is assumed (exact boundary fits are allowed).
- **Unpackable items**: The entire request is rejected with `422` rather than partially packing or returning a `500`.
- **Empty input**: Valid request; 0 packages require 0 boxes.
- **Unique IDs**: Each package in a request has a unique `id` (integer or string). Duplicate IDs are rejected with `422`.
- **Positive values**: Dimensions and weight must be strictly greater than `0`.

---

## Trade-offs & Future Improvements

- **Heuristic vs. optimal**: 3D bin-packing is NP-hard. The guillotine free-space heuristic is fast, deterministic, easy to reason about, and never produces overlapping placements, though it can occasionally miss a tighter non-guillotine arrangement.
- **Box cost vs. box count**: Right-sizing minimizes volume, not monetary shipping cost or dimensional weight. With a real carrier pricing model, we could optimize total shipping cost directly.
- **Split-space fragmentation**: Free-space splitting does not merge adjacent free cuboids or track full 3D `(x, y, z)` coordinates (maximal-rectangles / extreme-points would improve packing density on heterogeneous orders and return physical coordinates for warehouse pick-and-pack).
- **Physical constraints**: Future enhancements could add fragile/non-stackable flags, "this side up" orientation locks, padding/cushioning margins, and per-box void-fill reporting.
- **Observability & runtime**: Adding structured logging, request-size limits, and CI (linting + type checking + pytest) would harden the service for production.
