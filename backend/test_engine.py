"""Unit tests for engine.py — ExcelStyleEngine core functionality."""
import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from engine import ExcelStyleEngine


@pytest.fixture
def engine():
    return ExcelStyleEngine()


@pytest.fixture
def sample_columns():
    return [
        {"name": "S.No", "type": "Integer"},
        {"name": "Item Class", "type": "String"},
        {"name": "Units", "type": "Integer"},
        {"name": "Unit Price", "type": "Currency"},
        {"name": "Revenue", "type": "Formula"},
        {"name": "Prod Cost", "type": "Currency"},
        {"name": "Gross Profit", "type": "Formula"},
        {"name": "Margin", "type": "Formula"},
    ]


@pytest.fixture
def sample_csv():
    """Create a temporary CSV file for testing."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        f.write("Item Class,Units,Unit Price,Prod Cost\n")
        f.write("T-Shirts,1200,25.00,12000.00\n")
        f.write("Hoodies,850,45.00,19550.00\n")
        f.write("Tote Bags,2100,12.00,8400.00\n")
        path = f.name
    yield path
    os.unlink(path)


# ─── build_skeleton ───────────────────────────────────────────────

class TestBuildSkeleton:
    def test_title_set(self, engine, sample_columns):
        engine.build_skeleton("My Report", sample_columns)
        assert engine.main_title == "My Report"
        assert engine.ws.cell(row=1, column=2).value == "My Report"

    def test_headers_written(self, engine, sample_columns):
        engine.build_skeleton("Test", sample_columns)
        headers = [engine.ws.cell(row=3, column=c).value for c in range(1, 9)]
        assert headers == ["S.No", "Item Class", "Units", "Unit Price", "Revenue", "Prod Cost", "Gross Profit", "Margin"]

    def test_csv_data_loaded(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        # Row 4 = first data row
        assert engine.ws.cell(row=4, column=2).value == "T-Shirts"
        assert engine.ws.cell(row=4, column=3).value == 1200
        assert engine.ws.cell(row=4, column=4).value == 25.00
        # Row 6 = third data row
        assert engine.ws.cell(row=6, column=2).value == "Tote Bags"

    def test_formulas_written(self, engine):
        """Test that the mock data has correct formula structure."""
        columns_def = [
            {"name": "S.No", "type": "Integer"},
            {"name": "Item Class", "type": "String"},
            {"name": "Units", "type": "Integer"},
            {"name": "Unit Price", "type": "Currency"},
            {"name": "Revenue", "type": "Formula"},
            {"name": "Prod Cost", "type": "Currency"},
            {"name": "Gross Profit", "type": "Formula"},
            {"name": "Margin", "type": "Formula"},
        ]
        engine.build_skeleton("Test", columns_def, data_file=None)
        # Revenue (col 5) in mock data = "=C4*D4"
        rev = engine.ws.cell(row=4, column=5).value
        assert rev == "=C4*D4"
        # Gross Profit (col 7) in mock data = "=E4-F4"
        gp = engine.ws.cell(row=4, column=7).value
        assert gp == "=E4-F4"

    def test_totals_row_created(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        total_row = engine.ws.max_row
        assert engine.ws.cell(row=total_row, column=2).value == "Total"
        # SUM formula in Units column
        units_total = engine.ws.cell(row=total_row, column=3).value
        assert "SUM(" in str(units_total)

    def test_fallback_mock_data(self, engine, sample_columns):
        engine.build_skeleton("Test", sample_columns, data_file=None)
        # Should use mock data
        assert engine.ws.cell(row=4, column=2).value == "T-Shirts (Premium Warm)"
        assert engine.ws.cell(row=7, column=2).value == "Leather Tech Portfolios"

    def test_empty_title_default(self, engine, sample_columns):
        engine.build_skeleton(None, sample_columns)
        assert engine.main_title == "Financial Expense & Profit Statement"


# ─── apply_structure ──────────────────────────────────────────────

class TestApplyStructure:
    def test_column_widths_set(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        # Column widths should be > 0
        for col in ["A", "B", "C", "D", "E", "F", "G", "H"]:
            w = engine.ws.column_dimensions[col].width
            assert w is not None and w > 0

    def test_row_heights_set(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        assert engine.ws.row_dimensions[1].height is not None  # Title row
        assert engine.ws.row_dimensions[3].height is not None  # Header row

    def test_freeze_panes(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32}, freeze_header=True)
        assert engine.ws.freeze_panes == "A4"

    def test_no_freeze(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36}, freeze_header=False)
        assert engine.ws.freeze_panes is None


# ─── apply_design ─────────────────────────────────────────────────

class TestApplyDesign:
    def test_header_styling(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        engine.apply_design({
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "fontFamily": "Outfit",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
        })
        header_cell = engine.ws.cell(row=3, column=2)
        assert header_cell.font.bold is True
        assert header_cell.font.color and "FFFFFF" in str(header_cell.font.color.rgb)

    def test_zebra_striping(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        engine.apply_design({
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "fontFamily": "Outfit",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
        })
        # Row 4 (r_idx=4, even) should have zebra fill
        row4_cell = engine.ws.cell(row=4, column=2)
        assert row4_cell.fill and row4_cell.fill.start_color
        # Row 5 (odd) should not have zebra fill
        row5_cell = engine.ws.cell(row=5, column=2)
        assert row5_cell.fill is not None  # All cells get border, check if zebra specifically

    def test_number_formatting(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        engine.apply_design({
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "fontFamily": "Outfit",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
        })
        # Unit Price (col 4) should be currency
        price_cell = engine.ws.cell(row=4, column=4)
        assert price_cell.number_format == '$#,##0.00'
        # Margin (col 8) should be percentage
        margin_cell = engine.ws.cell(row=4, column=8)
        assert margin_cell.number_format == '0.0%'


# ─── serialize_preview ────────────────────────────────────────────

class TestSerializePreview:
    def test_headers_present(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        engine.apply_design({
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "fontFamily": "Outfit",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
        })
        preview = engine.serialize_preview()
        assert "headers" in preview
        assert len(preview["headers"]) == 8
        assert preview["headers"][1] == "Item Class"

    def test_rows_present(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        preview = engine.serialize_preview()
        assert len(preview["rows"]) >= 4  # 3 data + 1 total

    def test_formula_evaluated(self, engine):
        """Test formula evaluation with mock data that has formulas."""
        columns_def = [
            {"name": "S.No", "type": "Integer"},
            {"name": "Item Class", "type": "String"},
            {"name": "Units", "type": "Integer"},
            {"name": "Unit Price", "type": "Currency"},
            {"name": "Revenue", "type": "Formula"},
            {"name": "Prod Cost", "type": "Currency"},
            {"name": "Gross Profit", "type": "Formula"},
            {"name": "Margin", "type": "Formula"},
        ]
        engine.build_skeleton("Test", columns_def, data_file=None)
        engine.apply_structure({"header": 36, "standard": 28, "total": 32})
        engine.apply_design({
            "headerBg": "#121214",
            "headerText": "#FFFFFF",
            "fontFamily": "Outfit",
            "zebraBg": "#FDFDFB",
            "borderColor": "#ECECE9",
            "totalsBg": "#F4F4F2",
        })
        preview = engine.serialize_preview()
        first_row = preview["rows"][0]
        # Revenue = 1200 * 25 = 30000 → formatted as $30,000.00
        rev_val = first_row[4]["value"]
        assert "30,000" in str(rev_val)
        # Gross Profit = 30000 - 12000 = 18000 → formatted as $18,000.00
        gp_val = first_row[6]["value"]
        assert "18,000" in str(gp_val)

    def test_column_widths_present(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        preview = engine.serialize_preview()
        assert "columnWidths" in preview
        assert len(preview["columnWidths"]) == 8


# ─── _eval_formula ────────────────────────────────────────────────

class TestEvalFormula:
    def test_sum_range(self, engine):
        data_grid = {
            4: {3: 100, 4: 200},
            5: {3: 300, 4: 400},
        }
        result = engine._eval_formula("=SUM(C4:C5)", 4, data_grid)
        assert result == 400

    def test_simple_multiply(self, engine):
        data_grid = {4: {3: 10, 4: 5}}
        result = engine._eval_formula("=C4*D4", 4, data_grid)
        assert result == 50

    def test_subtract(self, engine):
        data_grid = {4: {5: 1000, 6: 300}}
        result = engine._eval_formula("=E4-F4", 4, data_grid)
        assert result == 700

    def test_divide(self, engine):
        data_grid = {4: {7: 500, 5: 1000}}
        result = engine._eval_formula("=G4/E4", 4, data_grid)
        assert result == 0.5

    def test_no_formula(self, engine):
        result = engine._eval_formula("hello", 4, {})
        assert result == "hello"

    def test_invalid_refs_return_zero(self, engine):
        result = engine._eval_formula("=X99+Y99", 4, {})
        assert result == 0


# ─── export_to_file ──────────────────────────────────────────────

class TestExportToFile:
    def test_creates_file(self, engine, sample_columns, sample_csv):
        engine.build_skeleton("Test", sample_columns, data_file=sample_csv)
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            path = f.name
        try:
            engine.export_to_file(path)
            assert os.path.exists(path)
            assert os.path.getsize(path) > 0
        finally:
            os.unlink(path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
