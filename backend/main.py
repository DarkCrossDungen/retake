import os
import json
import shutil
import uuid
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List

from backend.agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent
from backend.engine import ExcelStyleEngine
from backend.ocr_pipeline import ReceiptOCR, ImagePreprocessor
from backend.data_processor import DataProcessor, get_column_config

app = FastAPI(title="SheetAgent Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
engine = ExcelStyleEngine()
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")
UPLOAD_DIR = os.path.join(OUTPUT_DIR, "photo_uploads")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

current_config = {
    "provider": "ollama",
    "model": "tinyllama",
    "api_keys": {"openai": "", "anthropic": ""},
    "uploaded_file": None,
}

# OCR job tracking
ocr_jobs = {}  # job_id -> {status, progress, result, ...}


class ConfigUpdate(BaseModel):
    provider: str = "ollama"
    model: str = "tinyllama"
    openai_key: str = ""
    anthropic_key: str = ""


class CommandRequest(BaseModel):
    command: str
    stage: int


# ─── Configuration ───────────────────────────────────────────────

@app.post("/api/config")
def update_config(cfg: ConfigUpdate):
    current_config["provider"] = cfg.provider
    current_config["model"] = cfg.model
    current_config["api_keys"]["openai"] = cfg.openai_key
    current_config["api_keys"]["anthropic"] = cfg.anthropic_key
    return {"status": "ok", "config": current_config}


@app.get("/api/config")
def get_config():
    return current_config


# ─── File Upload ─────────────────────────────────────────────────

@app.post("/api/upload")
async def upload_data_file(file: UploadFile = File(...)):
    save_path = os.path.join(OUTPUT_DIR, file.filename)
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    current_config["uploaded_file"] = save_path
    return {"status": "ok", "filename": file.filename, "path": save_path}


# ─── Stage Execution (the core pipeline) ─────────────────────────

@app.post("/api/run-stage")
def run_stage(req: CommandRequest):
    """Runs one of the 5 stages and returns the action log + live preview."""
    model = current_config["model"]
    keys = current_config["api_keys"]
    data_file = current_config.get("uploaded_file")
    log = []

    try:
        if req.stage == 1:
            agent = SkeletonAgent(model_name=model, api_keys=keys)
            result = agent.run(req.command)
            engine.build_skeleton(
                title=result.get("mainTitle", "Untitled"),
                columns_def=result.get("columns", []),
                data_file=data_file,
            )
            log.append(f"[Stage 1] Title set: {result.get('mainTitle')}")
            log.append(f"[Stage 1] Columns created: {len(result.get('columns', []))}")
            log.append(f"[Stage 1] Data rows populated.")

        elif req.stage == 2:
            agent = StructureAgent(model_name=model, api_keys=keys)
            result = agent.run(req.command)
            heights = result.get("rowHeights", {"header": 36, "standard": 28, "total": 30})
            engine.apply_structure(heights, freeze_header=result.get("freezeHeader", True))
            log.append(f"[Stage 2] Column widths auto-adjusted.")
            log.append(f"[Stage 2] Row heights set: header={heights.get('header')}px, data={heights.get('standard')}px.")
            log.append(f"[Stage 2] Freeze panes applied.")

        elif req.stage == 3:
            agent = DesignAgent(model_name=model, api_keys=keys)
            result = agent.run(req.command)
            engine.apply_design(result)
            log.append(f"[Stage 3] Theme applied: {result.get('themeName', 'Custom')}")
            log.append(f"[Stage 3] Font: {result.get('fontFamily', 'Default')}")
            log.append(f"[Stage 3] Header, zebra, borders, totals styled.")

        elif req.stage == 4:
            agent = EnrichmentAgent(model_name=model, api_keys=keys)
            result = agent.run(req.command)
            charts = result.get("charts", [])
            images = result.get("productImageTags", {})
            engine.apply_enrichment(charts, images)
            log.append(f"[Stage 4] Charts added: {len(charts)}")
            log.append(f"[Stage 4] Image tags mapped: {len(images)}")

        elif req.stage == 5:
            # Final export
            out_path = os.path.join(OUTPUT_DIR, "SheetAgent_Output.xlsx")
            engine.export_to_file(out_path)
            log.append(f"[Stage 5] Final .xlsx exported to: {out_path}")

        # Get live preview data
        preview = engine.serialize_preview()

        return {
            "status": "ok",
            "stage": req.stage,
            "log": log,
            "preview": preview,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ─── Preview & Download ──────────────────────────────────────────

@app.get("/api/preview")
def get_preview():
    """Returns current spreadsheet state as JSON for the live grid."""
    try:
        return engine.serialize_preview()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/download")
def download_sheet():
    out_path = os.path.join(OUTPUT_DIR, "SheetAgent_Output.xlsx")
    if not os.path.exists(out_path):
        # Auto-export current state
        engine.export_to_file(out_path)
    return FileResponse(out_path, filename="SheetAgent_Output.xlsx")


@app.get("/health")
def health():
    """Check backend + Ollama + model availability."""
    result = {"status": "ok", "ollama": False, "model": False, "model_name": current_config.get("model", "tinyllama")}

    # Check Ollama
    try:
        import requests as req
        ollama_res = req.get("http://localhost:11434/api/tags", timeout=3)
        if ollama_res.status_code == 200:
            result["ollama"] = True
            models = ollama_res.json().get("models", [])
            model_name = current_config.get("model", "tinyllama")
            result["model"] = any(model_name in m.get("name", "") for m in models)
            result["available_models"] = [m.get("name", "") for m in models]
    except Exception:
        pass

    return result


# ─── OCR Photo Upload & Extraction ──────────────────────────────

@app.post("/api/ocr/upload")
async def upload_photos(files: List[UploadFile] = File(...)):
    """Upload multiple receipt/bill photos. Returns job_id for tracking."""
    job_id = str(uuid.uuid4())[:8]
    job_dir = os.path.join(UPLOAD_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)

    saved_files = []
    for file in files:
        save_path = os.path.join(job_dir, file.filename)
        with open(save_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        saved_files.append(save_path)

    ocr_jobs[job_id] = {
        "status": "uploaded",
        "total_photos": len(saved_files),
        "files": saved_files,
        "progress": {"current": 0, "total": len(saved_files), "stage": "ready"},
        "result": None,
        "error": None,
    }

    return {
        "status": "ok",
        "job_id": job_id,
        "total_photos": len(saved_files),
        "filenames": [f.filename for f in files],
    }


@app.get("/api/ocr/status/{job_id}")
def get_ocr_status(job_id: str):
    """Check OCR extraction progress."""
    if job_id not in ocr_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = ocr_jobs[job_id]
    return {
        "status": job["status"],
        "progress": job["progress"],
        "total_photos": job["total_photos"],
    }


@app.post("/api/ocr/process/{job_id}")
async def process_photos(job_id: str):
    """Start OCR extraction on uploaded photos. Uses GLM-OCR model."""
    if job_id not in ocr_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = ocr_jobs[job_id]
    job["status"] = "processing"

    model = current_config.get("model", "glm-ocr")
    ocr = ReceiptOCR(model=model)
    processor = DataProcessor()

    async def progress_cb(current, total, stage):
        job["progress"] = {"current": current, "total": total, "stage": stage}

    try:
        # Step 1: Run OCR extraction
        ocr_result = await ocr.extract_from_photos(
            job["files"], progress_callback=progress_cb
        )

        # Step 2: Process into clean DataFrame
        df = processor.process(ocr_result)

        if df.empty:
            job["status"] = "completed_empty"
            job["error"] = "No receipt data could be extracted from the photos."
            return {"status": "completed_empty", "message": "No data extracted"}

        # Step 3: Build styled Excel using ExcelStyleEngine
        styled_engine = ExcelStyleEngine()

        # Define columns matching OCR output
        columns_def = [
            {"name": "S.No", "type": "Integer"},
            {"name": "customer_name", "type": "String"},
            {"name": "phone", "type": "String"},
            {"name": "date", "type": "String"},
            {"name": "items_summary", "type": "String"},
            {"name": "total_quantity", "type": "Integer"},
            {"name": "subtotal", "type": "Currency"},
            {"name": "discount", "type": "Currency"},
            {"name": "total_amount", "type": "Currency"},
        ]

        # Save DataFrame as temp CSV for engine to read
        temp_csv = os.path.join(OUTPUT_DIR, f"ocr_temp_{job_id}.csv")
        export_df = df[["customer_name", "phone", "date", "items_summary",
                         "total_quantity", "subtotal", "discount", "total_amount"]].copy()
        export_df.insert(0, "S.No", range(1, len(export_df) + 1))
        export_df.to_csv(temp_csv, index=False)

        # Build skeleton with OCR data
        styled_engine.build_skeleton(
            title="Shop Bills & Receipts Data",
            columns_def=columns_def,
            data_file=temp_csv,
        )

        # Apply structure
        styled_engine.apply_structure(
            {"header": 36, "standard": 28, "total": 30},
            freeze_header=True,
        )

        # Apply design
        styled_engine.apply_design({
            "themeName": "Shop Receipts",
            "fontFamily": "Outfit",
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
            "profitAlert": {"column": "total_amount", "threshold": 1000, "colorSuccess": "#2B8A3E", "colorWarning": "#E67E22"},
        })

        # Export styled Excel
        out_path = os.path.join(OUTPUT_DIR, f"OCR_{job_id}.xlsx")
        styled_engine.export_to_file(out_path)

        # Cleanup temp CSV
        try:
            os.remove(temp_csv)
        except OSError:
            pass

        # Store results
        job["status"] = "completed"
        job["result"] = {
            "record_count": len(df),
            "columns": list(df.columns),
            "data": df.to_dict(orient="records"),
            "confidence_report": ocr_result.get("confidence_report"),
            "output_file": out_path,
        }

        return {
            "status": "completed",
            "job_id": job_id,
            "record_count": len(df),
            "confidence": ocr_result.get("confidence_report"),
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        job["status"] = "failed"
        job["error"] = str(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ocr/preview/{job_id}")
def get_ocr_preview(job_id: str):
    """Preview extracted data before final export."""
    if job_id not in ocr_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = ocr_jobs[job_id]
    if job["status"] != "completed" or not job["result"]:
        raise HTTPException(status_code=400, detail="Job not completed yet")

    result = job["result"]
    col_config = get_column_config()

    return {
        "title": "Shop Bills & Receipts Data",
        "headers": [c.get("label", c["name"]) for c in col_config["columns"]],
        "rows": result["data"],
        "columns": col_config["columns"],
        "record_count": result["record_count"],
        "confidence_report": result["confidence_report"],
    }


@app.get("/api/ocr/download/{job_id}")
def download_ocr_result(job_id: str):
    """Download the generated Excel file."""
    if job_id not in ocr_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = ocr_jobs[job_id]
    if not job.get("result") or not job["result"].get("output_file"):
        raise HTTPException(status_code=400, detail="No output file available")

    out_path = job["result"]["output_file"]
    if not os.path.exists(out_path):
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        out_path,
        filename=f"Receipts_{job_id}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.post("/api/ocr/edit/{job_id}")
def edit_ocr_record(job_id: str, record_index: int = Query(...), field: str = Query(...), value: str = Query(...)):
    """Edit a single extracted record before export."""
    if job_id not in ocr_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = ocr_jobs[job_id]
    if not job.get("result"):
        raise HTTPException(status_code=400, detail="Job not completed yet")

    data = job["result"]["data"]
    if 0 <= record_index < len(data):
        data[record_index][field] = value
        return {"status": "ok", "updated": data[record_index]}
    else:
        raise HTTPException(status_code=400, detail="Invalid record index")
