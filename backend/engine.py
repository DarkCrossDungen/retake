import os
import openpyxl
import pandas as pd
import re
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from openpyxl.drawing.image import Image as OpenpyxlImage


class ExcelStyleEngine:
    def __init__(self):
        self.wb = openpyxl.Workbook()
        self.ws = self.wb.active
        self.ws.title = "Styled Statement"
        self.main_title = "Q2 Personal Wealth & Expense Statement"
        self.columns_def = []

    _CURRENCY_KEYWORDS = ["budget", "actual", "spent", "amount", "salary", "income",
                          "expense", "payment", "rent", "price", "cost", "revenue",
                          "sales", "profit", "margin", "investment", "deposit",
                          "withdrawal", "fee", "tax", "total", "balance", "due",
                          "paid", "charge", "rate", "value", "fund"]
    _INTEGER_KEYWORDS = ["unit", "quantity", "count", "qty", "number", "hours",
                         "days", "weeks", "months", "year", "age", "score",
                         "rank", "index"]

    def _derive_columns_from_csv(self, csv_headers):
        csv_lower = [h.strip().lower() for h in csv_headers]
        cols = [{"name": "S.No", "type": "Integer"}]
        already_has_remaining = any("remain" in h for h in csv_lower)
        has_budget = any("budget" in h for h in csv_lower)
        has_actual = any("actual" in h for h in csv_lower)
        for h in csv_headers:
            h_stripped = h.strip()
            h_lower = h_stripped.lower()
            if "spent" in h_lower and not already_has_remaining:
                continue
            if h_lower in ["category", "item", "class", "product", "name",
                           "description", "type", "status", "note", "comment",
                           "tag", "label", "department", "vendor", "location"]:
                cols.append({"name": h_stripped, "type": "String"})
            elif "unit" in h_lower and "price" not in h_lower and "cost" not in h_lower:
                cols.append({"name": h_stripped, "type": "Integer"})
            elif any(kw in h_lower for kw in self._CURRENCY_KEYWORDS):
                cols.append({"name": h_stripped, "type": "Currency"})
            elif any(kw in h_lower for kw in self._INTEGER_KEYWORDS):
                cols.append({"name": h_stripped, "type": "Integer"})
            else:
                cols.append({"name": h_stripped, "type": "String"})
        return self._add_derived_formula_columns(cols, csv_headers)

    def _add_derived_formula_columns(self, columns, csv_headers):
        csv_lower = [h.strip().lower() for h in csv_headers]
        has_units = any("unit" in h and "price" not in h and "cost" not in h for h in csv_lower)
        has_price = any("price" in h for h in csv_lower)
        has_cost = any("cost" in h for h in csv_lower)
        has_revenue = any("revenue" in h or "sales" in h for h in csv_lower)
        has_profit = any("profit" in h for h in csv_lower)
        has_margin = any("margin" in h for h in csv_lower)
        has_remaining = any("remain" in h for h in csv_lower)
        has_budget = any("budget" in h for h in csv_lower)
        has_actual = any("actual" in h for h in csv_lower)
        has_variance = any("variance" in h or "varience" in h for h in csv_lower)

        if has_units and has_price and not has_revenue:
            columns.append({"name": "Revenue", "type": "Formula (Units * Price)",
                            "formula": None})
        if has_cost and not has_profit and (has_revenue or (has_units and has_price)):
            columns.append({"name": "Gross Profit", "type": "Formula (Revenue - Cost)",
                            "formula": None})
        if (has_revenue or (has_units and has_price)) and has_cost and not has_margin:
            columns.append({"name": "Margin", "type": "Formula (Profit / Revenue)",
                            "formula": None})
        if has_budget and has_actual and not has_remaining:
            columns.append({"name": "Remaining", "type": "Formula (Budget - Actual)",
                            "formula": None})
        if has_budget and has_actual and not has_variance:
            columns.append({"name": "Variance", "type": "Formula (Actual / Budget)",
                            "formula": None})
        return self._resolve_formula_columns(columns)

    def _resolve_formula_columns(self, columns):
        col_map = {}
        for idx, c in enumerate(columns):
            name = c.get("name", "").lower()
            col_map["units"] = col_map.get("units") or (idx if "unit" in name and "price" not in name and "cost" not in name else None)
            col_map["price"] = col_map.get("price") or (idx if "price" in name else None)
            col_map["cost"] = col_map.get("cost") or (idx if "cost" in name and "revenue" not in name else None)
            col_map["revenue"] = col_map.get("revenue") or (idx if name == "revenue" else None)
            col_map["profit"] = col_map.get("profit") or (idx if "gross profit" in name or name == "gross profit" else None)
            col_map["budget"] = col_map.get("budget") or (idx if "budget" in name else None)
            col_map["actual"] = col_map.get("actual") or (idx if "actual" in name else None)
            col_map["remaining"] = col_map.get("remaining") or (idx if "remain" in name else None)
        if col_map.get("revenue") is None:
            col_map["revenue"] = col_map.get("units")

        for i, col in enumerate(columns):
            name = col.get("name", "").lower()
            if "revenue" in name and col.get("formula") is None and col_map.get("units") is not None and col_map.get("price") is not None:
                u = get_column_letter(col_map["units"] + 1)
                p = get_column_letter(col_map["price"] + 1)
                col["formula"] = f"={u}{{row}}*{p}{{row}}"
            if "gross profit" in name and col.get("formula") is None:
                rev = get_column_letter((col_map.get("revenue") or col_map.get("units") or i - 1) + 1)
                cst = get_column_letter((col_map.get("cost") or i) + 1)
                col["formula"] = f"={rev}{{row}}-{cst}{{row}}"
            if "margin" in name and col.get("formula") is None:
                prof = get_column_letter((col_map.get("profit") or i - 1) + 1)
                rev = get_column_letter((col_map.get("revenue") or col_map.get("units") or i - 2) + 1)
                fb = f"{prof}{{row}}/{rev}{{row}}"
                col["formula"] = f'=IF({fb}>=0.5,"▲ "&TEXT({fb},"0.0%"),IF({fb}<=0.4,"▼ "&TEXT({fb},"0.0%"),TEXT({fb},"0.0%")))'
            if "remaining" in name and col.get("formula") is None and col_map.get("budget") is not None and col_map.get("actual") is not None:
                b = get_column_letter(col_map["budget"] + 1)
                a = get_column_letter(col_map["actual"] + 1)
                col["formula"] = f"={b}{{row}}-{a}{{row}}"
            if "variance" in name and col.get("formula") is None and col_map.get("actual") is not None and col_map.get("budget") is not None:
                a = get_column_letter(col_map["actual"] + 1)
                b = get_column_letter(col_map["budget"] + 1)
                col["formula"] = f"={a}{{row}}/{b}{{row}}"
        return columns

    def _validate_columns_def(self, columns_def, data_file=None):
        if not columns_def or len(columns_def) < 2:
            return self._default_columns()
        has_sno = any(c.get("name") in ["S.No", "SNo", "#"] for c in columns_def)
        if not has_sno:
            columns_def.insert(0, {"name": "S.No", "type": "Integer"})
        if data_file and os.path.exists(data_file):
            if data_file.endswith('.csv'):
                df = pd.read_csv(data_file)
            else:
                df = pd.read_excel(data_file)
            csv_headers = list(df.columns)
            derived = self._derive_columns_from_csv(csv_headers)
            if len(columns_def) < len(derived) * 0.6:
                return derived
        return columns_def

    def _default_columns(self):
        return [
            {"name": "S.No", "type": "Integer"},
            {"name": "Item Class", "type": "String"},
            {"name": "Units", "type": "Integer"},
            {"name": "Unit Price", "type": "Currency"},
            {"name": "Revenue", "type": "Formula (Units * Price)", "formula": "=C{row}*D{row}"},
            {"name": "Prod Cost", "type": "Currency"},
            {"name": "Gross Profit", "type": "Formula (Revenue - Cost)", "formula": "=E{row}-F{row}"},
            {"name": "Margin", "type": "Formula (Profit / Revenue)", "formula": '=IF(G{row}/E{row}>=0.5,"▲ "&TEXT(G{row}/E{row},"0.0%"),IF(G{row}/E{row}<=0.4,"▼ "&TEXT(G{row}/E{row},"0.0%"),TEXT(G{row}/E{row},"0.0%")))'},
        ]

    def build_skeleton(self, title, columns_def, data_file=None):
        self.ws.delete_rows(1, self.ws.max_row + 10)
        self.main_title = title or "Financial Expense & Profit Statement"
        if data_file and os.path.exists(data_file):
            if data_file.endswith('.csv'):
                df = pd.read_csv(data_file)
            else:
                df = pd.read_excel(data_file)
            csv_headers = list(df.columns)
            self.columns_def = self._derive_columns_from_csv(csv_headers)
        else:
            self.columns_def = self._validate_columns_def(columns_def, data_file)

        max_col = len(self.columns_def)
        self.ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        title_cell = self.ws.cell(row=1, column=1, value=self.main_title)
        title_cell.font = Font(name="Outfit", size=18, bold=True, color="2C3E50")
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        self.ws.row_dimensions[1].height = 48
        headers = [col["name"] for col in self.columns_def]
        for col_idx, header in enumerate(headers, 1):
            self.ws.cell(row=3, column=col_idx, value=header)

        data = []
        if data_file and os.path.exists(data_file):
            if data_file.endswith('.csv'):
                df = pd.read_csv(data_file)
            else:
                df = pd.read_excel(data_file)
            for index, row in df.iterrows():
                r_offset = index + 4
                row_data = []
                for col in self.columns_def:
                    if col.get("name") == "S.No":
                        row_data.append(index + 1)
                    elif "formula" in col:
                        f = col["formula"].replace("{row}", str(r_offset))
                        row_data.append(f)
                    elif col["name"] in df.columns:
                        val = row[col["name"]]
                        row_data.append(val)
                    else:
                        row_data.append("")
                data.append(row_data)
        else:
            data = [
                [1, "T-Shirts (Premium Warm)", 1200, 25.00, "=C4*D4", 12000.00, "=E4-F4", "=G4/E4"],
                [2, "Minimalist Hoodies", 850, 45.00, "=C5*D5", 19550.00, "=E5-F5", "=G5/E5"],
                [3, "Canvas Tote Bags", 2100, 12.00, "=C6*D6", 8400.00, "=E6-F6", "=G6/E6"],
                [4, "Leather Tech Portfolios", 420, 85.00, "=C7*D7", 22100.00, "=E7-F7", "=G7/E7"],
                [5, "Coffee Mugs", 300, 15.00, "=C8*D8", 2000.00, "=E8-F8", "=G8/E8"],
            ]

        for r_offset, row_values in enumerate(data, 4):
            for c_idx, val in enumerate(row_values, 1):
                self.ws.cell(row=r_offset, column=c_idx, value=val)

        total_row_idx = len(data) + 4
        has_sno = any(col.get("name") in ["S.No", "SNo", "Index", "ID", "No", "#"] for col in self.columns_def)
        if has_sno and len(self.columns_def) > 1:
            self.ws.cell(row=total_row_idx, column=1, value="")
            self.ws.cell(row=total_row_idx, column=2, value="Total")
        else:
            self.ws.cell(row=total_row_idx, column=1, value="Total")

        rev_col_letter = "E"
        gp_col_letter = "G"
        for idx, col in enumerate(self.columns_def, 1):
            name_lower = col.get("name", "").lower()
            if "revenue" in name_lower or "sales" in name_lower:
                rev_col_letter = get_column_letter(idx)
            elif "gross profit" in name_lower or "profit" in name_lower:
                gp_col_letter = get_column_letter(idx)

        for c_idx, col in enumerate(self.columns_def, 1):
            col_name = col.get("name", "")
            if col_name in ["S.No", "SNo", "Index", "ID", "No", "#"]:
                continue
            if has_sno and c_idx == 2:
                continue
            if not has_sno and c_idx == 1:
                continue
            if col["type"] in ["Currency", "Integer", "Formula (Units * Price)", "Formula (Revenue - Cost)"]:
                if "Margin" not in col_name and "Price" not in col_name:
                    col_letter = get_column_letter(c_idx)
                    self.ws.cell(row=total_row_idx, column=c_idx, value=f"=SUM({col_letter}4:{col_letter}{total_row_idx-1})")
            if "Margin" in col_name:
                self.ws.cell(row=total_row_idx, column=c_idx, value=f"={gp_col_letter}{total_row_idx}/{rev_col_letter}{total_row_idx}")

    def apply_structure(self, heights, freeze_header=True):
        if not isinstance(heights, dict):
            heights = {"header": 36, "standard": 28, "total": 30}
        for col in range(1, self.ws.max_column + 1):
            col_letter = get_column_letter(col)
            max_length = 0
            for cell in self.ws[col_letter]:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            adjusted_width = max(14, (max_length + 3) * 1.3)
            self.ws.column_dimensions[col_letter].width = adjusted_width

        self.ws.row_dimensions[1].height = 44
        self.ws.row_dimensions[2].height = 14
        self.ws.row_dimensions[3].height = heights.get("header", 36)
        total_row = self.ws.max_row
        for r in range(4, total_row):
            self.ws.row_dimensions[r].height = heights.get("standard", 28)
        self.ws.row_dimensions[total_row].height = heights.get("total", 32)
        if freeze_header:
            self.ws.freeze_panes = "A4"

    def apply_design(self, styling):
        if not isinstance(styling, dict):
            styling = {}

        theme = (styling.get("themeName") or "").lower()
        use_warm = any(w in theme for w in ["warm", "cream", "professional", "light"])
        use_cool = any(c in theme for c in ["cool", "corporate", "modern", "dark", "sleek"])
        use_dark = any(d in theme for d in ["dark", "midnight", "ocean", "forest"])

        title_font_family = "Outfit"
        header_font_family = "Outfit"
        body_font_family = "Inter"
        totals_font_family = "Inter"

        if use_warm or (not use_cool and not use_dark):
            header_bg = "2C3E50"
            header_text = "FFFFFF"
            zebra_bg = "F8F7F4"
            border_color = "E0DDD7"
            totals_bg = "EDE9E3"
            title_color = "2C3E50"
            profit_success = "2B8A3E"
            profit_warning = "D35400"
        elif use_cool:
            header_bg = "1E2A35"
            header_text = "FFFFFF"
            zebra_bg = "F5F6F8"
            border_color = "DDE1E6"
            totals_bg = "E8EBF0"
            title_color = "1E2A35"
            profit_success = "27AE60"
            profit_warning = "E67E22"
        elif use_dark:
            header_bg = "0D0D0D"
            header_text = "FFFFFF"
            zebra_bg = "1A1A1A"
            border_color = "333333"
            totals_bg = "222222"
            title_color = "FFFFFF"
            profit_success = "2ECC71"
            profit_warning = "E67E22"

        margin_threshold = 0.50
        margin_warning = 0.40

        header_fill = PatternFill(start_color=header_bg, end_color=header_bg, fill_type="solid")
        header_font = Font(name=header_font_family, size=11, bold=True, color=header_text)
        zebra_fill = PatternFill(start_color=zebra_bg, end_color=zebra_bg, fill_type="solid")
        totals_fill = PatternFill(start_color=totals_bg, end_color=totals_bg, fill_type="solid")
        profit_fill_success = PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid")
        profit_font_success = Font(name=body_font_family, size=10, color=profit_success, bold=True)
        profit_fill_warning = PatternFill(start_color="FFF3E0", end_color="FFF3E0", fill_type="solid")
        profit_font_warning = Font(name=body_font_family, size=10, color=profit_warning, bold=True)

        thin_border = Border(
            left=Side(style='thin', color=border_color),
            right=Side(style='thin', color=border_color),
            top=Side(style='thin', color=border_color),
            bottom=Side(style='thin', color=border_color),
        )
        double_bottom_border = Border(
            left=Side(style='thin', color=border_color),
            right=Side(style='thin', color=border_color),
            top=Side(style='thin', color=border_color),
            bottom=Side(style='double', color=header_bg),
        )

        max_col = self.ws.max_column
        if self.ws.merged_cells.ranges:
            for merged_range in list(self.ws.merged_cells.ranges):
                if merged_range.min_row == 1 and merged_range.max_row == 1:
                    self.ws.unmerge_cells(str(merged_range))
        self.ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        title_cell = self.ws.cell(row=1, column=1)
        title_cell.value = self.main_title
        title_cell.font = Font(name=title_font_family, size=18, bold=True, color=title_color)
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        self.ws.row_dimensions[1].height = 48

        for col in range(1, max_col + 1):
            cell = self.ws.cell(row=3, column=col)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        total_row = self.ws.max_row
        for r_idx in range(4, total_row):
            is_zebra = (r_idx % 2 == 0)
            for c_idx in range(1, max_col + 1):
                cell = self.ws.cell(row=r_idx, column=c_idx)
                cell.border = thin_border
                if is_zebra:
                    cell.fill = zebra_fill
                else:
                    if cell.fill and cell.fill.start_color and cell.fill.start_color.rgb not in ["00000000", "0"]:
                        pass
                    else:
                        cell.fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

                col_def = self.columns_def[c_idx - 1] if c_idx - 1 < len(self.columns_def) else {"type": "String", "name": ""}
                cname = col_def.get("name", "").lower()
                cell.font = Font(name=body_font_family, size=10)

                if "margin" in cname:
                    margin_pct = self._compute_row_margin(r_idx)
                    if margin_pct is not None:
                        if margin_pct >= margin_threshold:
                            cell.font = profit_font_success
                            cell.fill = profit_fill_success
                        elif margin_pct <= margin_warning:
                            cell.font = profit_font_warning
                            cell.fill = profit_fill_warning
                        else:
                            cell.font = Font(name=body_font_family, size=10)
                    else:
                        cell.font = Font(name=body_font_family, size=10)
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif any(t in col_def.get("type", "") for t in ["Currency", "Integer"]) or \
                     any(k in cname for k in ["revenue", "cost", "price", "profit"]):
                    is_curr = any(x in cname for x in ["price", "cost", "revenue", "profit"]) or "Currency" in col_def.get("type", "")
                    cell.number_format = '$#,##0.00' if is_curr else '#,##0'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif "units" in cname or col_def.get("type") == "Integer":
                    cell.number_format = '#,##0'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        for c_idx in range(1, max_col + 1):
            cell = self.ws.cell(row=total_row, column=c_idx)
            cell.fill = totals_fill
            cell.font = Font(name=totals_font_family, size=11, bold=True)
            cell.border = double_bottom_border
            col_def = self.columns_def[c_idx - 1] if c_idx - 1 < len(self.columns_def) else {"type": "String", "name": ""}
            cname = col_def.get("name", "").lower()
            if any(x in cname for x in ["price", "cost", "revenue", "profit"]) or "Currency" in col_def.get("type", ""):
                cell.number_format = '$#,##0.00'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif "margin" in cname:
                cell.number_format = '0.0%'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif "units" in cname or col_def.get("type") == "Integer":
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal="right", vertical="center")

    def _compute_row_margin(self, row_idx):
        try:
            units_col = None
            price_col = None
            cost_col = None
            for idx, col in enumerate(self.columns_def, 1):
                name = col.get("name", "").lower()
                if "units" in name and "price" not in name and "cost" not in name:
                    units_col = idx
                elif ("price" in name or "unit price" in name) and "cost" not in name:
                    price_col = idx
                elif "cost" in name and "prod" in name:
                    cost_col = idx
            if units_col is None or price_col is None or cost_col is None:
                return None
            units_val = self.ws.cell(row=row_idx, column=units_col).value
            price_val = self.ws.cell(row=row_idx, column=price_col).value
            cost_val = self.ws.cell(row=row_idx, column=cost_col).value
            if not all(isinstance(v, (int, float)) for v in [units_val, price_val, cost_val]):
                return None
            revenue = units_val * price_val
            if revenue == 0:
                return None
            gross_profit = revenue - cost_val
            return gross_profit / revenue
        except:
            return None

    def apply_enrichment(self, charts_cfg, image_tags=None):
        if not isinstance(charts_cfg, list):
            charts_cfg = []
        max_col = self.ws.max_column
        total_row = self.ws.max_row

        rev_col = None
        cost_col = None
        profit_col = None
        for idx, col in enumerate(self.columns_def, 1):
            name = col.get("name", "").lower()
            if "revenue" in name or "sales" in name:
                rev_col = idx
            if "cost" in name and "revenue" not in name:
                cost_col = idx
            if "gross profit" in name:
                profit_col = idx

        for cfg in charts_cfg:
            if not isinstance(cfg, dict):
                continue
            try:
                chart = BarChart()
                chart.type = "col"
                chart.style = 10
                chart.title = cfg.get("title", "Revenue & Cost Comparison")
                chart.y_axis.title = "Amount ($)"
                chart.x_axis.title = "Products"
                chart.width = 20
                chart.height = 12

                from openpyxl.chart.series import DataPoint
                from openpyxl.drawing.fill import PatternFillProperties, ColorChoice
                from copy import deepcopy

                data_min_col = rev_col or 5
                data_max_col = profit_col or (cost_col or 6)
                max_data_row = total_row - 1
                if max_data_row > 3:
                    data = Reference(self.ws, min_col=data_min_col, min_row=3, max_col=data_max_col, max_row=max_data_row)
                    categories = Reference(self.ws, min_col=2, min_row=4, max_row=max_data_row)
                    chart.add_data(data, titles_from_data=True)
                    chart.set_categories(categories)

                    chart_pos = f"B{total_row + 2}"
                    self.ws.add_chart(chart, chart_pos)
            except:
                pass

        if not charts_cfg and rev_col and cost_col:
            try:
                chart = BarChart()
                chart.type = "col"
                chart.style = 10
                chart.title = "Revenue vs Cost Analysis"
                chart.y_axis.title = "Amount ($)"
                chart.x_axis.title = "Products"
                chart.width = 20
                chart.height = 12

                max_data_row = total_row - 1
                data = Reference(self.ws, min_col=min(rev_col, cost_col), min_row=3,
                                max_col=max(rev_col, cost_col), max_row=max_data_row)
                categories = Reference(self.ws, min_col=2, min_row=4, max_row=max_data_row)
                chart.add_data(data, titles_from_data=True)
                chart.set_categories(categories)

                self.ws.add_chart(chart, f"B{total_row + 2}")
            except:
                pass

        if image_tags and isinstance(image_tags, dict):
            for r_idx in range(4, total_row):
                val = self.ws.cell(row=r_idx, column=2).value
                if val and val in image_tags:
                    img_path = f"{image_tags[val]}.png"
                    if os.path.exists(img_path):
                        try:
                            img = OpenpyxlImage(img_path)
                            img.width = 30
                            img.height = 30
                            self.ws.add_image(img, f"A{r_idx}")
                        except:
                            pass

    def export_to_file(self, filepath):
        self.wb.save(filepath)

    def _eval_formula(self, formula_str, row_idx, data_grid):
        try:
            eq = formula_str.lstrip('=')
            sum_match = re.search(r'SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)', eq)
            if sum_match:
                c1, r1, c2, r2 = sum_match.groups()
                c1_idx = openpyxl.utils.column_index_from_string(c1)
                s = 0
                for r in range(int(r1), int(r2) + 1):
                    v = data_grid.get(r, {}).get(c1_idx, 0)
                    if isinstance(v, (int, float)):
                        s += v
                return s
            refs = set(re.findall(r'[A-Z]+\d+', formula_str))
            for ref in refs:
                col_letter = ''.join([c for c in ref if c.isalpha()])
                r_num = int(''.join([c for c in ref if c.isdigit()]))
                c_idx = openpyxl.utils.column_index_from_string(col_letter)
                val = data_grid[r_num][c_idx] if r_num in data_grid and c_idx in data_grid[r_num] else 0
                if isinstance(val, str) and val.startswith('='):
                    val = 0
                eq = eq.replace(ref, str(val))
            if re.fullmatch(r'[\d+\-*/(). ]+', eq):
                return eval(eq)
        except:
            pass
        return formula_str

    def serialize_preview(self):
        headers = []
        rows = []
        data_grid = {}
        for r_idx in range(4, self.ws.max_row + 1):
            data_grid[r_idx] = {}
            for c_idx in range(1, self.ws.max_column + 1):
                data_grid[r_idx][c_idx] = self.ws.cell(row=r_idx, column=c_idx).value
        for col in range(1, self.ws.max_column + 1):
            headers.append(self.ws.cell(row=3, column=col).value or "")
        for r_idx in range(4, self.ws.max_row + 1):
            for c_idx in range(1, self.ws.max_column + 1):
                val = data_grid[r_idx][c_idx]
                if isinstance(val, str) and val.startswith("="):
                    eval_val = self._eval_formula(val, r_idx, data_grid)
                    data_grid[r_idx][c_idx] = eval_val
        for r_idx in range(4, self.ws.max_row + 1):
            row_cells = []
            for c_idx in range(1, self.ws.max_column + 1):
                cell = self.ws.cell(row=r_idx, column=c_idx)
                try:
                    bg_rgb = cell.fill.start_color.rgb if cell.fill and cell.fill.start_color else ""
                    bg_hex = f"#{bg_rgb[-6:]}" if bg_rgb and len(bg_rgb) >= 6 and bg_rgb not in ["00000000", "0"] else ""
                except:
                    bg_hex = ""
                try:
                    fg_rgb = cell.font.color.rgb if cell.font and cell.font.color else ""
                    fg_hex = f"#{fg_rgb[-6:]}" if fg_rgb and len(fg_rgb) >= 6 and fg_rgb not in ["00000000", "0"] else ""
                except:
                    fg_hex = ""
                cell_style = {
                    "background": bg_hex,
                    "color": fg_hex,
                    "fontWeight": "bold" if cell.font and cell.font.bold else "normal",
                    "align": cell.alignment.horizontal if cell.alignment else "left",
                }
                raw_val = data_grid[r_idx][c_idx]
                val_str = str(raw_val) if raw_val is not None else ""
                if isinstance(raw_val, (int, float)):
                    if cell.number_format == '$#,##0.00':
                        val_str = f"${raw_val:,.2f}"
                    elif cell.number_format == '0.0%':
                        val_str = f"{raw_val*100:.1f}%"
                        if raw_val > 0.5:
                            val_str += " ↑"
                            cell_style["color"] = "#2B8A3E"
                        elif raw_val < 0.4:
                            val_str += " ↓"
                            cell_style["color"] = "#D35400"
                    elif cell.number_format == '#,##0':
                        val_str = f"{raw_val:,.0f}"
                row_cells.append({
                    "value": val_str,
                    "formula": cell.value if isinstance(cell.value, str) and cell.value.startswith("=") else None,
                    "style": cell_style,
                })
            rows.append(row_cells)
        column_widths = []
        for col in range(1, self.ws.max_column + 1):
            col_letter = get_column_letter(col)
            val_width = self.ws.column_dimensions[col_letter].width
            column_widths.append(int((val_width or 14) * 7.2))
        return {
            "title": self.main_title,
            "headers": headers,
            "rows": rows,
            "columnWidths": column_widths,
            "rowHeights": [self.ws.row_dimensions[r].height or 28 for r in range(3, self.ws.max_row + 1)],
        }
