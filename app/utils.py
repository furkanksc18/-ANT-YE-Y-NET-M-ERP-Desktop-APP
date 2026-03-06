import logging
import re
from datetime import datetime

def normalize_date(s: str) -> str:
    if not s:
        return ""
    s = s.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.fullmatch(r"(\d{2})[./-](\d{2})[./-](\d{4})", s)
    if m:
        d, M, y = m.groups()
        try:
            return datetime(int(y), int(M), int(d)).strftime("%Y-%m-%d")
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{4})[./-](\d{2})[./-](\d{2})", s)
    if m:
        y, M, d = m.groups()
        try:
            return datetime(int(y), int(M), int(d)).strftime("%Y-%m-%d")
        except ValueError:
            pass
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y.%m.%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s).strftime("%Y-%m-%d")
    except Exception:
        return s


def parse_tl(s: str) -> float:
    raw = s
    s = (s or "").strip()
    if not s:
        return 0.0
    s = s.replace("₺", "").replace(" ", "")
    has_dot = "." in s
    has_comma = "," in s
    if has_dot and has_comma:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif has_comma and not has_dot:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        raise ValueError(f"Geçersiz tutar: '{raw}'")


def parse_yevmiye_lines(data: str):
    import re
    items = []
    for line in (data or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if re.search(r"[;\t]", line):
            parts = [p.strip() for p in re.split(r"[;\t]", line)]
            used_comma_split = False
        else:
            parts = [p.strip() for p in line.split(",")]
            used_comma_split = True
        if len(parts) < 2:
            raise ValueError(f"Sütun eksik: {line}")
        tarih_in = parts[0]
        calisan = parts[1]
        santiye = parts[2] if len(parts) > 2 else ""
        if used_comma_split:
            aciklama = ",".join(parts[3:]).strip() if len(parts) > 3 else ""
        else:
            aciklama = " ".join(parts[3:]).strip() if len(parts) > 3 else ""
        items.append((tarih_in, calisan, santiye, "", aciklama))
    return items


def parse_odemeler_lines(data: str):
    import re
    items = []
    for line in (data or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if re.search(r"[;\t]", line):
            parts = [p.strip() for p in re.split(r"[;\t]", line)]
            used_comma_split = False
        else:
            parts = [p.strip() for p in line.split(",")]
            used_comma_split = True
        if len(parts) < 5:
            raise ValueError(f"Sütun eksik: {line}")
        calisan = parts[0]
        tarih_in = parts[1]
        odeme_yontemi = parts[2]
        if used_comma_split and len(parts) >= 6 and re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})*|\d+)", parts[-2]) and re.fullmatch(r"\d{2}", parts[-1]):
            tutar_txt = parts[-2] + "," + parts[-1]
            aciklama = ",".join(parts[3:-2]).strip()
        else:
            tutar_txt = parts[-1]
            aciklama = ",".join(parts[3:-1]).strip()
        items.append((tarih_in, calisan, odeme_yontemi, aciklama, tutar_txt))
    return items
