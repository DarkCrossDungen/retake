import json
import requests
import re


def _validate_skeleton(result):
    if not isinstance(result, dict):
        return None
    if not result.get("mainTitle") or not isinstance(result.get("mainTitle"), str):
        return None
    cols = result.get("columns", [])
    if not isinstance(cols, list) or len(cols) < 3:
        return None
    has_formula = any("formula" in c for c in cols)
    has_currency = any("currency" in c.get("type", "").lower() for c in cols)
    if not has_formula and not has_currency:
        return None
    return result


def _validate_structure(result):
    if not isinstance(result, dict):
        return None
    if not result.get("rowHeights"):
        return None
    if not isinstance(result.get("freezeHeader"), bool):
        result["freezeHeader"] = True
    return result


def _validate_design(result):
    if not isinstance(result, dict):
        return None
    bg = result.get("headerBg", "")
    if isinstance(bg, str):
        bg_clean = bg.lstrip("#").lower()
        if bg_clean in ["ffffff", "f8f8f2", "f0f0f0", "f5f5f5", ""]:
            return None
    font = result.get("fontFamily", "")
    if font.lower() in ["", "arial", "calibri", "times new roman", "helvetica"]:
        return None
    return result


def _validate_enrichment(result):
    if not isinstance(result, dict):
        return None
    return result


class SpreadsheetAgent:
    def __init__(self, model_name="tinyllama", api_keys=None):
        self.model_name = model_name
        self.api_keys = api_keys or {}

    def call_llm(self, system_prompt, user_prompt):
        if self.model_name == "claude3.5" and self.api_keys.get("anthropic"):
            return self._call_claude(system_prompt, user_prompt)
        elif self.model_name == "gpt4o" and self.api_keys.get("openai"):
            return self._call_gpt(system_prompt, user_prompt)
        else:
            return self._call_ollama(system_prompt, user_prompt)

    def _call_ollama(self, system, user):
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": self.model_name.replace(" (Local Offline)", ""),
            "prompt": f"System Guidelines:\n{system}\n\nUser Request:\n{user}",
            "stream": False,
            "format": "json",
        }
        try:
            response = requests.post(url, json=payload, timeout=300)
            if response.status_code == 200:
                result = response.json()
                raw = result.get("response", "{}")
                parsed = json.loads(raw)
                validated = self._validate_result(parsed)
                if validated is not None:
                    return validated
        except Exception as e:
            print(f"[Ollama warning] {e}")
        return self._get_strict_fallback(system)

    def _call_claude(self, system, user):
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_keys.get("anthropic"),
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": "claude-3-5-sonnet-20241022",
            "max_tokens": 4000,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        try:
            res = requests.post(url, json=payload, headers=headers)
            if res.status_code == 200:
                raw = res.json()["content"][0]["text"]
                parsed = json.loads(raw)
                validated = self._validate_result(parsed)
                if validated is not None:
                    return validated
        except Exception as e:
            print(f"[Claude error] {e}")
        return self._get_strict_fallback(system)

    def _call_gpt(self, system, user):
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('openai')}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "gpt-4o",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            res = requests.post(url, json=payload, headers=headers)
            if res.status_code == 200:
                raw = res.json()["choices"][0]["message"]["content"]
                parsed = json.loads(raw)
                validated = self._validate_result(parsed)
                if validated is not None:
                    return validated
        except Exception as e:
            print(f"[GPT error] {e}")
        return self._get_strict_fallback(system)

    def _validate_result(self, parsed):
        return parsed

    def _get_strict_fallback(self, system):
        if "Skeleton" in system:
            return {
                "mainTitle": "Q2 Product Sales & Profit Analysis",
                "columns": [
                    {"name": "S.No", "type": "Integer"},
                    {"name": "Item Class", "type": "String"},
                    {"name": "Units", "type": "Integer"},
                    {"name": "Unit Price", "type": "Currency"},
                    {"name": "Revenue", "type": "Formula (Units * Price)", "formula": "=C{row}*D{row}"},
                    {"name": "Prod Cost", "type": "Currency"},
                    {"name": "Gross Profit", "type": "Formula (Revenue - Cost)", "formula": "=E{row}-F{row}"},
                    {"name": "Margin", "type": "Formula (Profit / Revenue)", "formula": "=G{row}/E{row}"},
                ],
            }
        elif "Structural" in system:
            return {
                "columnWidths": [50, 260, 90, 100, 120, 110, 130, 100],
                "rowHeights": {"header": 38, "standard": 28, "total": 32},
                "freezeHeader": True,
            }
        elif "Design" in system:
            return {
                "themeName": "Warm Professional",
                "fontFamily": "Outfit",
                "headerBg": "#121214",
                "headerText": "#FFFFFF",
                "zebraBg": "#FDFDFB",
                "borderColor": "#ECECE9",
                "totalsBg": "#F4F4F2",
                "profitAlert": {"column": "Margin", "threshold": 0.50, "colorSuccess": "#2B8A3E", "colorWarning": "#E67E22"},
            }
        elif "Enrichment" in system:
            return {
                "charts": [
                    {"type": "bar", "title": "Revenue & Cost Comparison", "range": "E2:F6", "position": "A10"},
                ],
                "productImageTags": {
                    "T-Shirts (Premium Warm)": "clothing_tshirt",
                    "Minimalist Hoodies": "clothing_hoodie",
                    "Canvas Tote Bags": "accessory_totebag",
                    "Leather Tech Portfolios": "accessory_portfolio",
                },
            }
        return {}


class SkeletonAgent(SpreadsheetAgent):
    def run(self, prompt):
        system = """You are a Skeleton Spreadsheet Planner.
Analyze the user's request and raw transaction headers to structure the spreadsheet.
Determine:
1. A clear, human-readable 'mainTitle'.
2. An array of 'columns' with name, type (String, Integer, Currency, or Formula), and formula template if applicable.

For product sales data with columns like Item Class, Units, Unit Price, Prod Cost:
- Create 8 columns: S.No, Item Class, Units, Unit Price, Revenue (=C*D), Prod Cost, Gross Profit (=E-F), Margin (=G/E)
- Units get type Integer, prices/costs get Currency, formulas get Formula type with formula field

Return strictly JSON:
{
  "mainTitle": "Sheet Header Title",
  "columns": [
    {"name": "S.No", "type": "Integer"},
    {"name": "Revenue", "type": "Formula (Units * Price)", "formula": "=C{row}*D{row}"}
  ]
}"""
        raw = self.call_llm(system, prompt)
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
        else:
            parsed = raw
        validated = _validate_skeleton(parsed)
        if validated is not None:
            return validated
        print("[SkeletonAgent] AI output invalid, using fallback")
        return self._get_strict_fallback(system)


class StructureAgent(SpreadsheetAgent):
    def run(self, prompt):
        system = """You are an Excel Structural Architect.
Determine spatial sizes for columns and rows to ensure comfortable legibility.
Headers should be spacious (35-38px), data rows elegant (26-28px), totals prominent (30-32px).
Lock panes so header columns stay frozen.

Return strictly JSON:
{
  "columnWidths": [60, 240, 100, 100, 130, 110, 130, 110],
  "rowHeights": {"header": 38, "standard": 28, "total": 32},
  "freezeHeader": true
}"""
        raw = self.call_llm(system, prompt)
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
        else:
            parsed = raw
        validated = _validate_structure(parsed)
        if validated is not None:
            return validated
        print("[StructureAgent] AI output invalid, using fallback")
        return self._get_strict_fallback(system)


class DesignAgent(SpreadsheetAgent):
    def run(self, prompt):
        system = """You are a Premium Spreadsheet Graphic Designer.
Your design aesthetic is minimal, elegant, and corporate (Notion meets Linear).

CRITICAL RULES:
1. Use DARK header background (#121214) with WHITE text (#FFFFFF) — this is non-negotiable
2. Font must be "Outfit" — clean, modern sans-serif
3. Zebra stripes using very faint cream (#FDFDFB)
4. Thin borders (#ECECE9) on all cells
5. Totals row with #F4F4F2 background
6. Never use dark purple, neon, or heavy borders

Return strictly JSON:
{
  "themeName": "Warm Professional",
  "fontFamily": "Outfit",
  "headerBg": "#121214",
  "headerText": "#FFFFFF",
  "zebraBg": "#FDFDFB",
  "borderColor": "#ECECE9",
  "totalsBg": "#F4F4F2",
  "profitAlert": {"column": "Margin", "threshold": 0.50, "colorSuccess": "#2B8A3E", "colorWarning": "#E67E22"}
}"""
        raw = self.call_llm(system, prompt)
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
        else:
            parsed = raw
        validated = _validate_design(parsed)
        if validated is not None:
            return validated
        print("[DesignAgent] AI output invalid, using fallback")
        return self._get_strict_fallback(system)


class EnrichmentAgent(SpreadsheetAgent):
    def run(self, prompt):
        system = """You are an Excel Enrichment Specialist.
Decide what visual charts would fit the user's data totals (e.g., a Column Bar chart comparing revenue vs costs).
Match row descriptions to categories for product image tags.

Return strictly JSON:
{
  "charts": [
    {"type": "bar", "title": "Revenue & Cost Comparison", "range": "E2:F6", "position": "A10"}
  ],
  "productImageTags": {
    "T-Shirts (Premium Warm)": "clothing_tshirt"
  }
}"""
        raw = self.call_llm(system, prompt)
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
        else:
            parsed = raw
        validated = _validate_enrichment(parsed)
        if validated is not None:
            return validated
        print("[EnrichmentAgent] AI output invalid, using fallback")
        return self._get_strict_fallback(system)
