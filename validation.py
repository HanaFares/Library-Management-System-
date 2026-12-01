from decimal import Decimal, InvalidOperation

def money(value, *, optional=False, maximum=Decimal("9999999999.99")):
    if optional and value in (None, ""):
        return None
    try:
        result = Decimal(str(value))
        if not result.is_finite() or result < 0 or result > maximum:
            raise ValueError("Invalid non-negative amount.")
        rounded = result.quantize(Decimal("0.01"))
        if rounded != result:
            raise ValueError("Use at most two decimal places.")
        return rounded
    except (InvalidOperation, TypeError):
        raise ValueError("Invalid monetary amount.") from None

def required_text(value, limit, label):
    value = (value or "").strip()
    if not value or len(value) > limit:
        raise ValueError(f"{label} is required (maximum {limit} characters).")
    return value

def optional_text(value, limit, label):
    value = (value or "").strip()
    if len(value) > limit:
        raise ValueError(f"{label} must have at most {limit} characters.")
    return value or None

def positive_id(value, *, optional=False):
    if optional and value in (None, ""):
        return None
    try:
        result = int(value)
    except (ValueError, TypeError):
        raise ValueError("Select a valid record.") from None
    if result <= 0 or result > 2147483647:
        raise ValueError("Select a valid record.")
    return result
