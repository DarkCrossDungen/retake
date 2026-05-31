"""
Test script for OCR Pipeline with GLM-OCR
Tests receipt image extraction and prints results to terminal.
"""

import os
import sys
import json
import time
import asyncio

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

from backend.ocr_pipeline import ReceiptOCR, ImagePreprocessor
from backend.data_processor import DataProcessor
from backend.engine import ExcelStyleEngine

TEST_IMAGES_DIR = os.path.join(os.path.dirname(__file__), "assets", "test-receipts")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output", "test_results")


def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}")


def print_section(text):
    print(f"\n--- {text} ---")


def test_single_image(ocr, image_path):
    """Test OCR on a single image."""
    filename = os.path.basename(image_path)
    print(f"\n  Processing: {filename}")

    # Preprocess
    preprocessor = ImagePreprocessor()
    start = time.time()
    try:
        base64_data = preprocessor.preprocess(image_path)
        preprocess_time = time.time() - start
        print(f"  Preprocessed: {preprocess_time:.2f}s")
    except Exception as e:
        print(f"  [FAIL] Preprocessing failed: {e}")
        return None

    # OCR extraction
    start = time.time()
    result = asyncio.run(ocr.client.analyze_image(
        base64_data,
        "Extract all transaction data from this receipt/bill image. Return a JSON array with customer_name, phone, date, items, subtotal, discount, total_amount, payment_method. Return ONLY valid JSON."
    ))
    ocr_time = time.time() - start
    print(f"  GLM-OCR response: {ocr_time:.2f}s")

    # Print result
    if "error" in result:
        print(f"  [FAIL] Error: {result['error']}")
        return None
    else:
        print(f"  [OK] Success")
        print(f"  Extracted data:")
        print(f"    {json.dumps(result, indent=4, default=str)[:500]}")
        return result


def test_batch(ocr, image_paths):
    """Test batch processing of multiple images."""
    print_section("BATCH PROCESSING")

    start = time.time()
    image_data = []
    preprocessor = ImagePreprocessor()

    for path in image_paths:
        try:
            base64_data = preprocessor.preprocess(path)
            image_data.append({
                "path": path,
                "filename": os.path.basename(path),
                "base64": base64_data,
            })
        except Exception as e:
            print(f"  [FAIL] Failed to preprocess {os.path.basename(path)}: {e}")

    print(f"  Preprocessed {len(image_data)} images in {time.time() - start:.2f}s")

    # Run batch extraction
    start = time.time()
    results = asyncio.run(ocr.client.batch_analyze(image_data))
    batch_time = time.time() - start

    print(f"  Batch extraction: {batch_time:.2f}s")
    print(f"  Average per image: {batch_time/len(image_data):.2f}s")

    # Count successes
    successes = sum(1 for r in results if "error" not in r)
    failures = len(results) - successes

    print(f"\n  Results: {successes}/{len(results)} successful, {failures} failed")

    return results, image_data


def test_data_processing(raw_results, image_data):
    """Test Pandas data processing."""
    print_section("DATA PROCESSING (Pandas)")

    # Build extraction list
    extractions = []
    for data, raw in zip(image_data, raw_results):
        extractions.append({
            "filename": data["filename"],
            "data": raw,
            "status": "error" if "error" in raw else "success",
        })

    # Process
    processor = DataProcessor()
    ocr_result = {
        "raw_extractions": extractions,
        "merged_data": {"records": [], "stats": {}},
    }

    # Merge locally
    successful = [e for e in extractions if e["status"] == "success"]
    if successful:
        merged = ocr._local_merge(successful)
        ocr_result["merged_data"] = merged

    df = processor.process(ocr_result)

    if df.empty:
        print(f"  [FAIL] No data extracted")
        return None

    print(f"  Records extracted: {len(df)}")
    print(f"  Columns: {list(df.columns)}")
    print(f"\n  Data preview:")
    print(df.to_string(index=False))

    return df


def test_styled_export(df):
    """Test ExcelStyleEngine styled export."""
    print_section("STYLED EXCEL EXPORT")

    engine = ExcelStyleEngine()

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

    # Save as temp CSV
    temp_csv = os.path.join(OUTPUT_DIR, "_temp.csv")
    export_df = df[["customer_name", "phone", "date", "items_summary",
                     "total_quantity", "subtotal", "discount", "total_amount"]].copy()
    export_df.insert(0, "S.No", range(1, len(export_df) + 1))
    export_df.to_csv(temp_csv, index=False)

    # Build engine
    engine.build_skeleton("Test Receipts Data", columns_def, temp_csv)
    engine.apply_structure({"header": 36, "standard": 28, "total": 30}, freeze_header=True)
    engine.apply_design({
        "themeName": "Test",
        "fontFamily": "Outfit",
        "headerBg": "#121214",
        "headerText": "#FFFFFF",
        "zebraBg": "#FDFDFB",
        "borderColor": "#ECECE9",
        "totalsBg": "#F4F4F2",
    })

    # Export
    out_path = os.path.join(OUTPUT_DIR, "Receipts_Styled_Test.xlsx")
    engine.export_to_file(out_path)

    # Cleanup
    os.remove(temp_csv)

    print(f"  [OK] Styled Excel saved: {out_path}")
    print(f"  File size: {os.path.getsize(out_path)} bytes")

    return out_path


def main():
    print_header("OCR PIPELINE TEST — GLM-OCR")

    # Check test images
    if not os.path.exists(TEST_IMAGES_DIR):
        print(f"  [FAIL] Test images directory not found: {TEST_IMAGES_DIR}")
        return

    image_files = [f for f in os.listdir(TEST_IMAGES_DIR) if f.endswith(('.jpg', '.jpeg', '.png'))]
    if not image_files:
        print(f"  [FAIL] No images found in {TEST_IMAGES_DIR}")
        return

    print(f"  Found {len(image_files)} test images")
    image_paths = [os.path.join(TEST_IMAGES_DIR, f) for f in image_files]

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Initialize OCR
    ocr = ReceiptOCR(model="glm-ocr")

    # Test 1: Single image
    print_section("SINGLE IMAGE TEST")
    test_single_image(ocr, image_paths[0])

    # Test 2: Batch processing
    batch_results, image_data = test_batch(ocr, image_paths)

    # Test 3: Data processing
    df = test_data_processing(batch_results, image_data)

    # Test 4: Styled export
    if df is not None and not df.empty:
        test_styled_export(df)

    # Summary
    print_header("TEST COMPLETE")
    print(f"  Images tested: {len(image_files)}")
    print(f"  Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
