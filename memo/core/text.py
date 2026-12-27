"""Comparing what people write: Arabic and Persian spellings and digits count as the same."""

_SAME = str.maketrans("يكىةۀأإآ۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "یکیههااا01234567890123456789")


def normalize(text: str) -> str:
    return text.translate(_SAME).replace("\u200c", " ").replace("ـ", "").lower()
