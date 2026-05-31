import re
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime


class DataProcessor:
    """Cleans, validates, and structures extracted receipt data into a spreadsheet-ready format."""

    # Indian phone number patterns
    PHONE_PATTERNS = [
        r"^[6-9]\d{9}$",  # Indian mobile
        r"^\+91\d{10}$",  # With country code
        r"^0\d{10}$",     # With leading zero
        r"^\d{10}$",      # Plain 10 digit
    ]

    # Date formats to try
    DATE_FORMATS = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d %b %Y",
    ]

    def process(self, ocr_result: dict) -> pd.DataFrame:
        """
        Process OCR result into clean DataFrame ready for Excel export.

        Args:
            ocr_result: Output from ReceiptOCR.extract_from_photos()

        Returns:
            Clean pandas DataFrame
        """
        merged = ocr_result.get("merged_data", {})
        records = merged.get("records", [])

        if not records:
            return pd.DataFrame()

        # Build DataFrame
        df = pd.DataFrame(records)

        # Clean each column
        df = self._clean_names(df)
        df = self._clean_phones(df)
        df = self._clean_dates(df)
        df = self._clean_amounts(df)
        df = self._add_derived_columns(df)
        df = self._reorder_columns(df)

        return df

    def _clean_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize customer names."""
        if "customer_name" in df.columns:
            df["customer_name"] = (
                df["customer_name"]
                .astype(str)
                .str.strip()
                .str.title()
                .str.replace(r"\s+", " ", regex=True)
            )
            df["customer_name"] = df["customer_name"].replace(["None", "nan", ""], "Unknown")
        return df

    def _clean_phones(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate and format phone numbers."""
        if "phone" in df.columns:
            df["phone"] = df["phone"].astype(str).str.strip()

            def clean_phone(val):
                if not val or val in ["None", "nan", ""]:
                    return ""
                # Remove all non-digits
                digits = re.sub(r"\D", "", val)
                # Remove leading 91 or 0 if present and number is long
                if len(digits) > 10:
                    if digits.startswith("91"):
                        digits = digits[2:]
                    elif digits.startswith("0"):
                        digits = digits[1:]
                # Validate
                if len(digits) == 10 and digits[0] in "6789":
                    return digits
                return val  # Return original if can't validate

            df["phone"] = df["phone"].apply(clean_phone)
        return df

    def _clean_dates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Parse and standardize dates."""
        if "date" in df.columns:
            def parse_date(val):
                if not val or val in ["None", "nan", ""]:
                    return ""
                val = str(val).strip()
                for fmt in self.DATE_FORMATS:
                    try:
                        parsed = datetime.strptime(val, fmt)
                        return parsed.strftime("%Y-%m-%d")
                    except ValueError:
                        continue
                # Try pandas parser as last resort
                try:
                    parsed = pd.to_datetime(val)
                    return parsed.strftime("%Y-%m-%d")
                except Exception:
                    return val

            df["date"] = df["date"].apply(parse_date)
        return df

    def _clean_amounts(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ensure numeric amounts are clean numbers."""
        amount_cols = [
            "subtotal", "discount", "total_amount",
            "total_quantity", "unit_price", "total",
        ]
        for col in amount_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        return df

    def _add_derived_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add useful calculated columns."""
        # Serial number
        df.insert(0, "S.No", range(1, len(df) + 1))

        # Profit/Loss indicator (if total > 0 = profit, else loss)
        if "total_amount" in df.columns:
            df["Status"] = df["total_amount"].apply(
                lambda x: "Profit" if x > 0 else "Loss" if x < 0 else "Break-even"
            )

        # Source photo count
        if "source_photos" in df.columns:
            df["Photos Count"] = df["source_photos"].apply(
                lambda x: len(x) if isinstance(x, list) else 1
            )

        return df

    def _reorder_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Put columns in a logical order for shop owners."""
        ideal_order = [
            "S.No",
            "customer_name",
            "phone",
            "date",
            "items_summary",
            "total_quantity",
            "subtotal",
            "discount",
            "total_amount",
            "Status",
            "payment_method",
            "confidence",
            "Photos Count",
            "source_photos",
        ]
        # Only include columns that exist
        ordered = [c for c in ideal_order if c in df.columns]
        remaining = [c for c in df.columns if c not in ordered]
        return df[ordered + remaining]

    def to_excel(
        self,
        df: pd.DataFrame,
        output_path: str,
        title: str = "Shop Bills & Receipts Data",
    ):
        """Export DataFrame to styled Excel file."""
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Receipts Data", startrow=3)

            ws = writer.sheets["Receipts Data"]

            # Title
            ws.cell(row=1, column=1, value=title)
            ws.cell(row=1, column=1).font = Font(name="Outfit", size=16, bold=True)

            # Header styling
            header_fill = PatternFill(start_color="121214", end_color="121214", fill_type="solid")
            header_font = Font(name="Outfit", size=11, bold=True, color="FFFFFF")
            thin_border = Border(
                left=Side(style="thin", color="ECECE9"),
                right=Side(style="thin", color="ECECE9"),
                top=Side(style="thin", color="ECECE9"),
                bottom=Side(style="thin", color="ECECE9"),
            )

            for col in range(1, len(df.columns) + 1):
                cell = ws.cell(row=3, column=col)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = thin_border

            # Auto-width columns
            for col in range(1, len(df.columns) + 1):
                col_letter = get_column_letter(col)
                max_len = max(
                    len(str(df.columns[col - 1])),
                    df.iloc[:, col - 1].astype(str).str.len().max() if len(df) > 0 else 0,
                )
                ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

            # Format amount columns
            for col_name in ["subtotal", "discount", "total_amount", "unit_price", "total"]:
                if col_name in df.columns:
                    col_idx = list(df.columns).index(col_name) + 1
                    for row in range(4, len(df) + 4):
                        cell = ws.cell(row=row, column=col_idx)
                        cell.number_format = "#,##0.00"
                        cell.alignment = Alignment(horizontal="right")

            # Format phone column
            if "phone" in df.columns:
                phone_idx = list(df.columns).index("phone") + 1
                for row in range(4, len(df) + 4):
                    ws.cell(row=row, column=phone_idx).number_format = "@"

            # Freeze header
            ws.freeze_panes = "A4"

        return output_path


def get_column_config() -> dict:
    """Returns column definitions for the frontend spreadsheet grid."""
    return {
        "columns": [
            {"name": "S.No", "type": "Integer", "width": 60},
            {"name": "customer_name", "label": "Customer Name", "type": "String", "width": 180},
            {"name": "phone", "label": "Phone", "type": "String", "width": 130},
            {"name": "date", "label": "Date", "type": "Date", "width": 120},
            {"name": "items_summary", "label": "Items Purchased", "type": "String", "width": 250},
            {"name": "total_quantity", "label": "Qty", "type": "Integer", "width": 60},
            {"name": "subtotal", "label": "Subtotal", "type": "Currency", "width": 110},
            {"name": "discount", "label": "Discount", "type": "Currency", "width": 100},
            {"name": "total_amount", "label": "Total Amount", "type": "Currency", "width": 130},
            {"name": "Status", "type": "String", "width": 100},
            {"name": "payment_method", "label": "Payment", "type": "String", "width": 100},
            {"name": "confidence", "type": "String", "width": 90},
            {"name": "Photos Count", "label": "Photos", "type": "Integer", "width": 70},
        ],
        "title": "Shop Bills & Receipts Data",
    }
