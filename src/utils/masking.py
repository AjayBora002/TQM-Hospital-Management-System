"""
masking.py -- Q07 Data Privacy & Input Masking Helpers (ABHA, Pincode, Dates, Amounts, Phone).
"""


def mask_abha(abha: str) -> str:
    digits = "".join(ch for ch in str(abha or "") if ch.isdigit())
    if len(digits) < 6:
        return "XX-XXXX-XXXX-XXXX" if abha else ""
    return f"{digits[:2]}-XXXX-XXXX-{digits[-4:]}"


def mask_pincode(pin: str) -> str:
    digits = "".join(ch for ch in str(pin or "") if ch.isdigit())
    if len(digits) < 4:
        return "***" if pin else ""
    return f"{digits[:3]}***"


def mask_date(date_str: str) -> str:
    s = str(date_str or "").strip()
    if len(s) >= 4 and s[:4].isdigit():
        return f"{s[:4]}-**-**"
    return "****-**-**"


def mask_amount(amount) -> str:
    try:
        val = float(amount)
    except (TypeError, ValueError):
        return "₹***"
    s = f"{int(round(abs(val)))}"
    if len(s) <= 2:
        return "₹**"
    return f"₹{s[0]}{'*' * (len(s) - 2)}{s[-1]}"
