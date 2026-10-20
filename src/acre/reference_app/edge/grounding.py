"""Conservative extraction of explicit values; never invent user business data."""
import re


def extract_content(component: str, prompt: str):
    """Return only unambiguous text structures supported by the typed protocol."""
    if component in {"BarChart", "Metrics"}:
        pairs = re.findall(r"([\w][\w .%-]{0,60}?)\s*=\s*(-?\d+(?:[.,]\d+)?)\b", prompt)
        if pairs:
            items = []
            for label, value in pairs[:24 if component == "BarChart" else 8]:
                # Leading instruction before ':' is not a data label.
                label = label.strip()
                number = float(value.replace(",", "."))
                if component == "BarChart":
                    if number < 0:
                        return None  # This bounded bar chart contract supports nonnegative values.
                    items.append({"label": label, "value": number})
                else:
                    items.append({"label": label, "value": value, "detail": "Uit je invoer"})
            return {"component": component, "items": items}
    if component == "Tasks" and ":" in prompt:
        tail = prompt.split(":", 1)[1]
        labels = [re.sub(r"^[-*\d.)\s]+", "", label).strip() for label in re.split(r"[,;\n]", tail)]
        labels = [label for label in labels if label]
        if labels and all(len(label) <= 200 for label in labels):
            return {"component": "Tasks", "items": [{"label": label, "done": False} for label in labels[:30]]}
    if component == "DataTable":
        lines = [line.strip().strip("|") for line in prompt.splitlines() if "|" in line]
        rows = [[cell.strip() for cell in line.split("|")] for line in lines]
        rows = [row for row in rows if not all(re.fullmatch(r"[-: ]+", cell) for cell in row)]
        if len(rows) >= 2 and 1 <= len(rows[0]) <= 12 and all(len(row) == len(rows[0]) for row in rows):
            return {"component": "DataTable", "columns": rows[0], "rows": rows[1:101]}
    return None
