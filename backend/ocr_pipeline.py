import os
import json
import base64
import asyncio
import aiohttp
from PIL import Image, ImageEnhance, ImageFilter
import io
from typing import List, Dict, Optional


# GLM-OCR optimized prompts — short, direct, structured
GLM_OCR_RECEIPT_PROMPT = """Extract all transaction data from this receipt/bill image.

Return a JSON array with this exact structure:
[
  {
    "customer_name": "name or null",
    "phone": "phone number or null",
    "date": "YYYY-MM-DD or null",
    "items": [{"description": "item name", "quantity": number, "unit_price": number, "total": number}],
    "subtotal": number or null,
    "discount": number or null,
    "total_amount": number or null,
    "payment_method": "cash/card/upi or null",
    "notes": "any extra text"
  }
]

Rules:
- Extract EVERY entry visible, even partial ones
- For unclear text, use your best guess
- Numbers must be numeric (no currency symbols)
- Phone numbers keep as string
- If not a receipt, return {"error": "not_a_receipt", "raw_text": "visible text"}
- Return ONLY valid JSON, no other text"""

GLM_OCR_MERGE_PROMPT = """You have extracted data from multiple receipt photos. Merge and deduplicate.

Entries:
{entries}

Rules:
1. Same customer + same date = merge items, sum amounts
2. Names in Title Case
3. Remove exact duplicates
4. Calculate missing totals

Return JSON:
{{
  "records": [
    {{
      "customer_name": "string",
      "phone": "string",
      "date": "YYYY-MM-DD",
      "items_summary": "item names comma separated",
      "total_quantity": number,
      "subtotal": number,
      "discount": number,
      "total_amount": number,
      "payment_method": "string",
      "source_photos": ["filename"],
      "confidence": "high|medium|low"
    }}
  ],
  "stats": {{
    "total_records": number,
    "unique_customers": number,
    "total_revenue": number
  }}
}}"""


class ImagePreprocessor:
    """Enhances receipt/bill images for better OCR accuracy."""

    @staticmethod
    def preprocess(image_path: str) -> str:
        """Preprocess image and return base64 encoded result."""
        img = Image.open(image_path)

        if img.mode != "RGB":
            img = img.convert("RGB")

        # GLM-OCR works best with 720px+ short edge
        min_width = 720
        if img.width < min_width:
            ratio = min_width / img.width
            img = img.resize(
                (int(img.width * ratio), int(img.height * ratio)),
                Image.LANCZOS,
            )

        # Brightness analysis
        gray = img.convert("L")
        avg_brightness = sum(gray.getdata()) / len(list(gray.getdata()))

        # Adaptive contrast (1.5 for normal, 2.0 for faint writing)
        contrast_level = 1.5 if avg_brightness > 120 else 2.0
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(contrast_level)

        # Sharpen
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(1.8)

        # Fix dark/bright photos
        if avg_brightness < 100:
            enhancer = ImageEnhance.Brightness(img)
            img = enhancer.enhance(1.25)
        elif avg_brightness > 200:
            enhancer = ImageEnhance.Brightness(img)
            img = enhancer.enhance(0.85)

        # Light denoise
        img = img.filter(ImageFilter.MedianFilter(size=3))

        # Auto-rotate
        try:
            from PIL import ExifTags
            exif = img._getexif()
            if exif:
                for tag, value in exif.items():
                    if ExifTags.TAGS.get(tag) == "Orientation":
                        if value == 3:
                            img = img.rotate(180, expand=True)
                        elif value == 6:
                            img = img.rotate(270, expand=True)
                        elif value == 8:
                            img = img.rotate(90, expand=True)
        except (AttributeError, KeyError):
            pass

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=92)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    @staticmethod
    def preprocess_aggressive(image_path: str) -> str:
        """More aggressive preprocessing for very bad images."""
        img = Image.open(image_path)

        if img.mode != "RGB":
            img = img.convert("RGB")

        # Scale up more for aggressive mode
        if img.width < 1024:
            ratio = 1024 / img.width
            img = img.resize(
                (int(img.width * ratio), int(img.height * ratio)),
                Image.LANCZOS,
            )

        # High contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.5)

        # Grayscale then back — makes text pop
        img = img.convert("L").convert("RGB")

        # Heavy sharpen
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(2.5)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=95)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")


class OllamaVisionClient:
    """Async client for Ollama vision models — optimized for GLM-OCR."""

    def __init__(self, model: str = "glm-ocr", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url

    async def analyze_image(self, image_base64: str, prompt: str) -> dict:
        """Send image to Ollama and parse JSON response."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": [image_base64] if image_base64 else [],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.05,  # GLM-OCR: very low for consistency
                "num_predict": 2048,
            },
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=90),
                ) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        raw = result.get("response", "{}")
                        return json.loads(raw)
                    else:
                        return {"error": f"ollama_status_{resp.status}"}
        except aiohttp.ClientError as e:
            return {"error": f"ollama_unreachable: {str(e)}"}
        except json.JSONDecodeError:
            return {"error": "invalid_json_from_model"}
        except Exception as e:
            return {"error": str(e)}

    async def batch_analyze(self, image_data_list: List[dict]) -> List[dict]:
        """Process multiple images with controlled concurrency."""
        semaphore = asyncio.Semaphore(3)  # Max 3 concurrent

        async def process_one(item):
            async with semaphore:
                return await self.analyze_image(
                    item["base64"],
                    GLM_OCR_RECEIPT_PROMPT,
                )

        tasks = [process_one(item) for item in image_data_list]
        return await asyncio.gather(*tasks)


class ReceiptOCR:
    """Main OCR pipeline for receipt/bill extraction using GLM-OCR."""

    def __init__(self, model: str = "glm-ocr"):
        self.client = OllamaVisionClient(model=model)
        self.preprocessor = ImagePreprocessor()

    async def extract_from_photos(
        self, photo_paths: List[str], progress_callback=None
    ) -> dict:
        """
        Main entry: Takes photo paths, returns structured data.

        Returns:
            {
                "raw_extractions": [...],
                "merged_data": {...},
                "confidence_report": {...}
            }
        """
        results = {
            "raw_extractions": [],
            "merged_data": None,
            "confidence_report": None,
        }

        # Step 1: Preprocess all images
        image_data = []
        for i, path in enumerate(photo_paths):
            if progress_callback:
                await progress_callback(i + 1, len(photo_paths), "preprocessing")

            try:
                base64_data = self.preprocessor.preprocess(path)
                image_data.append({
                    "path": path,
                    "filename": os.path.basename(path),
                    "base64": base64_data,
                })
            except Exception as e:
                try:
                    base64_data = self.preprocessor.preprocess_aggressive(path)
                    image_data.append({
                        "path": path,
                        "filename": os.path.basename(path),
                        "base64": base64_data,
                    })
                except Exception:
                    results["raw_extractions"].append({
                        "filename": os.path.basename(path),
                        "error": f"preprocessing_failed: {str(e)}",
                    })

        # Step 2: GLM-OCR extraction
        if progress_callback:
            await progress_callback(0, len(image_data), "GLM-OCR analyzing")

        raw_results = await self.client.batch_analyze(image_data)

        for i, (data, raw) in enumerate(zip(image_data, raw_results)):
            extraction = {
                "filename": data["filename"],
                "data": raw,
                "status": "error" if "error" in raw else "success",
            }
            results["raw_extractions"].append(extraction)

            if progress_callback:
                await progress_callback(i + 1, len(image_data), "extracted")

        # Step 3: Merge extractions (local Python merge — fast, no LLM needed)
        if progress_callback:
            await progress_callback(0, 0, "merging")

        successful = [
            r for r in results["raw_extractions"] if r["status"] == "success"
        ]

        if successful:
            merged = self._local_merge(successful)
            results["merged_data"] = merged
            results["confidence_report"] = self._generate_confidence_report(
                results["raw_extractions"]
            )

        return results

    def _local_merge(self, extractions: List[dict]) -> dict:
        """Local Python merge — no LLM call needed, fast and reliable."""
        import pandas as pd

        records = []
        for ext in extractions:
            data = ext["data"]
            if isinstance(data, list):
                for entry in data:
                    entry["_source"] = ext["filename"]
                    records.append(entry)
            elif isinstance(data, dict) and "error" not in data:
                data["_source"] = ext["filename"]
                records.append(data)

        if not records:
            return {"records": [], "stats": {"total_records": 0}}

        # Build DataFrame
        df = pd.DataFrame(records)

        # Clean names
        if "customer_name" in df.columns:
            df["customer_name"] = (
                df["customer_name"]
                .astype(str)
                .str.strip()
                .str.title()
                .replace(["None", "nan", ""], "Unknown")
            )

        # Clean phones — keep as string
        if "phone" in df.columns:
            df["phone"] = df["phone"].astype(str).str.strip()
            df["phone"] = df["phone"].replace(["None", "nan"], "")

        # Parse dates
        if "date" in df.columns:
            df["date"] = df["date"].astype(str).str.strip()
            df["date"] = df["date"].replace(["None", "nan"], "")

        # Summarize items
        def summarize_items(row):
            items = row.get("items", [])
            if isinstance(items, list) and items:
                return ", ".join([i.get("description", "") for i in items if i.get("description")])
            return ""

        def sum_quantities(row):
            items = row.get("items", [])
            if isinstance(items, list) and items:
                return sum(i.get("quantity", 0) or 0 for i in items)
            return 0

        if "items" in df.columns:
            df["items_summary"] = df.apply(summarize_items, axis=1)
            df["total_quantity"] = df.apply(sum_quantities, axis=1)

        # Ensure numeric
        for col in ["subtotal", "discount", "total_amount"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        # Source photos
        if "_source" in df.columns:
            df["source_photos"] = df["_source"].apply(lambda x: [x] if x else [])

        # Select output columns
        output_cols = [
            "customer_name", "phone", "date", "items_summary",
            "total_quantity", "subtotal", "discount", "total_amount",
            "payment_method", "source_photos",
        ]
        existing = [c for c in output_cols if c in df.columns]
        df = df[existing].fillna("")

        return {
            "records": df.to_dict(orient="records") if not df.empty else [],
            "stats": {
                "total_records": len(df),
                "unique_customers": df["customer_name"].nunique() if "customer_name" in df.columns else 0,
                "total_revenue": float(df["total_amount"].sum()) if "total_amount" in df.columns else 0,
            },
        }

    def _generate_confidence_report(self, extractions: List[dict]) -> dict:
        """Analyze extraction quality."""
        total = len(extractions)
        success = sum(1 for e in extractions if e["status"] == "success")
        errors = total - success

        low_confidence = 0
        for ext in extractions:
            if ext["status"] == "success":
                data = ext["data"]
                if isinstance(data, list):
                    for entry in data:
                        if entry.get("notes") and "?" in str(entry.get("notes", "")):
                            low_confidence += 1

        return {
            "total_photos": total,
            "successful_extractions": success,
            "failed_extractions": errors,
            "low_confidence_entries": low_confidence,
            "overall_quality": (
                "high" if success > 0 and low_confidence == 0
                else "medium" if success > 0
                else "low"
            ),
        }
