"""'Hey Nova' uyandırma eşleştirici (konuşma tanıma çıktısı üzerinde, eğitim gerektirmez).

Küçük bir Whisper modeli kısa konuşma parçalarını yazıya çevirir; bu modül yazının içinde
"Nova" geçip geçmediğine bakar ve varsa sözcükten sonraki komutu ayıklar:
    "Hey Nova, saat kaç?"  ->  (True, "saat kaç")
    "Hey Nova"             ->  (True, "")
"""
import difflib
import re

_TR = str.maketrans({"İ": "i", "I": "ı", "Â": "â"})
WAKE = "nova"
THRESHOLD = 0.8
GREETINGS = {"hey", "hay", "hei", "hi", "ey", "he", "yo", "selam", "merhaba"}


def _norm(word: str) -> str:
    w = word.translate(_TR).lower()
    w = w.replace("ö", "o").replace("ó", "o").replace("â", "a").replace("ı", "i")
    return re.sub(r"[^a-z0-9]", "", w)


def _is_wake(a: str) -> bool:
    return bool(a) and difflib.SequenceMatcher(None, a, WAKE).ratio() >= THRESHOLD


def split_wake(text: str) -> tuple[bool, str]:
    """(uyandırma sözcüğü geçti mi, sözcükten sonraki komut metni)"""
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    norm = [_norm(w) for w in words]
    for i, n in enumerate(norm):
        if n in GREETINGS and i + 1 >= len(norm):
            continue
        # tek sözcük ("nova", "nova'ya", "növa") veya bölünmüş ("no va")
        stem = re.sub(r"(ya|ye)$", "", n) if len(n) > 4 else n  # "Nova'ya" -> "nova"
        if _is_wake(stem) or _is_wake(n):
            return True, " ".join(words[i + 1:]).strip(" ,.!?;:")
        if i + 1 < len(norm) and _is_wake(n + norm[i + 1]):
            return True, " ".join(words[i + 2:]).strip(" ,.!?;:")
    return False, ""
