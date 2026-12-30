# How to Run and Test the API

## 1. Go to the project folder

```powershell
cd C:\Users\Dell\OneDrive\Desktop\assement\shipping-box-packer
```

## 2. Install dependencies

```powershell
pip install -r requirements.txt
```

## 3. Start the API server

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

You should see:
```text
Uvicorn running on http://0.0.0.0:8000
```

Keep this terminal open while testing the API.

*(Press `Ctrl + C` to stop the server.)*

---

## 4. Test the API in your browser (easiest)

Open: **http://localhost:8000/docs**

1. Click **`POST /pack`** → **Try it out**.
2. Paste this sample payload:
   ```json
   [
     { "id": 123, "width": 10, "height": 10, "length": 10, "weight": 5 },
     { "id": 125, "width": 5, "height": 5, "length": 10, "weight": 10 }
   ]
   ```
3. Click **Execute**.
4. Expected response (`200 OK`):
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

---

## 5. Test the API from PowerShell (second terminal)

### Health check
```powershell
Invoke-RestMethod -Method Get -Uri http://localhost:8000/health
```

### List available boxes
```powershell
Invoke-RestMethod -Method Get -Uri http://localhost:8000/boxes
```

### Pack packages (valid request)
```powershell
$body = '[
  { "id": 123, "width": 10, "height": 10, "length": 10, "weight": 5 },
  { "id": 125, "width": 5,  "height": 5,  "length": 10, "weight": 10 }
]'
Invoke-RestMethod -Method Post -Uri http://localhost:8000/pack -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5
```

### Empty input (returns `0` boxes)
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/pack -ContentType "application/json" -Body '[]'
```

### Unpackable package (returns `422`)
```powershell
$body = '[{ "id": 99, "width": 500, "height": 100, "length": 100, "weight": 10 }]'
curl.exe -i -X POST http://localhost:8000/pack -H "Content-Type: application/json" -d $body
```

### Invalid input - negative dimension (returns `422`)
```powershell
$body = '[{ "id": 1, "width": -10, "height": 10, "length": 10, "weight": 5 }]'
curl.exe -i -X POST http://localhost:8000/pack -H "Content-Type: application/json" -d $body
```

### Invalid input - duplicate IDs (returns `422`)
```powershell
$body = '[{ "id": 1, "width": 10, "height": 10, "length": 10, "weight": 5 }, { "id": 1, "width": 5, "height": 5, "length": 5, "weight": 2 }]'
curl.exe -i -X POST http://localhost:8000/pack -H "Content-Type: application/json" -d $body
```

---

## 6. Run automated tests

In a terminal inside `shipping-box-packer`:

```powershell
pytest -v
```

Expected output: `25 passed`.
