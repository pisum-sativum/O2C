from datetime import datetime


def generate_doc_no(prefix: str, seq: int) -> str:
    return f"{prefix}-{datetime.utcnow().strftime('%Y%m%d')}-{seq:05d}"


def round2(value: float) -> float:
    return round(value + 1e-9, 2)
