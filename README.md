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
└── requirements.txt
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
pip install -r requirements.txt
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

Implemented in [`app/packer.py`](app/packer.py) using a straightforward **First-Fit Decreasing (FFD)** heuristic:

1. **Validate upfront**: Reject duplicate package IDs and check that every package can fit alone in at least one box. All unpackable packages are reported together.
2. **Sort largest-first**: Sort packages by descending volume (tie-breaker: descending weight).
3. **Rule for "fits"**: A package can be added to an open box if:
   - the package itself fits inside the box's dimensions (90° rotation allowed by comparing sorted dimensions),
   - the remaining volume is enough for the package's volume, and
   - the remaining weight capacity is enough for the package's weight.
4. **Minimize box count**: When a new box is needed, open the largest available box so subsequent items can share it.
5. **Right-size**: After all packages are placed, replace each used box with the smallest catalogue box (by volume) that still satisfies the size, volume, and weight rules for its assigned packages.

---

## Assumptions

- **Consistent units**: Package and box dimensions/weights use the same units.
- **Multiple items per box**: Allowed, bounded by single-item dimensions, total volume, and max weight.
- **Rotation**: Packages may be rotated orthogonally by 90° along any axis.
- **Internal dimensions**: No extra padding or wall thickness is assumed; exact boundary fits are allowed.
- **Unpackable items**: Reject the request with `422` and report every unpackable package with the reason.
- **Empty input**: Valid request returning `0` boxes.
- **Unique positive input**: Package IDs must be unique; dimensions and weight must be greater than `0`.

---

## Trade-offs & Future Improvements

- **Volume check vs. full 3D placement**: Checking remaining volume plus single-item dimensions is simple, fast, and easy to reason about, though two oddly shaped items whose volumes sum below the box volume could still fail to fit physically without overlapping. With more time, I would add a 3D coordinate placement check (e.g. shelf or extreme-point packing).
- **Heuristic vs. optimal**: First-Fit Decreasing is fast and predictable, but not guaranteed to find the globally optimal packing for all inputs.
- **Cost vs. box count**: Right-sizing picks the smallest box by volume. In production, we could optimize total carrier shipping cost instead.
- **Extra constraints**: Fragile flags, non-stackable items, "this side up" rules, and padding margins could be added next.
