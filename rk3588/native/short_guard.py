"""Conservative extra vetoes for a single short utterance, never an accuracy score."""
import re
import unicodedata

TURN = re.compile(r"\[(\d{1,3})\.(\d{2})\]\[S(\d{2})\]([^\[\]]+)\[(\d{1,3})\.(\d{2})\]")
NUMBER = re.compile(r"[0-9零〇一二两三四五六七八九十百千万亿]+(?:[点.][0-9零〇一二两三四五六七八九十百千万亿]+)?")
UNIT = re.compile(r"毫秒|秒|分钟|小时|毫安|安培|伏特|千瓦|兆帕|千帕|毫米|厘米|千米|米|摄氏度|千克|公斤|毫升|百分之|%|(?<![a-z])(?:mpa|kpa|pa|kw|mw|kv|ma|mm|cm|km|kg|ms|mhz|khz|hz|db|v|a|w)(?![a-z])")
POLARITY = re.compile(r"有没有|是不是|能不能|要不要|可不可以|需不需要|行不行|是否|没有|不用|不要|不|没|(?<![识区分级类特个判鉴])别|禁止|不得|无需|不能|取消|停止|关闭|开启|必须|允许|拒绝|吗")
MODEL = re.compile(r"[a-z]+(?:[-_]?\d+[a-z0-9]*)+")
SIGN = re.compile(r"(?:[+-]|负|正|减|加)(?=[0-9零〇一二两三四五六七八九十])")


def _markers(text):
    s = re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).lower())
    return tuple(p.findall(s) for p in (POLARITY, NUMBER, SIGN, UNIT, MODEL))


def veto(draft, generated, duration_ms):
    if not draft.strip() or duration_ms <= 0:
        return "missing_context"
    text = ""
    pos = 0
    previous = 0
    generated = generated.strip()
    for turn in TURN.finditer(generated):
        if generated[pos:turn.start()].strip():
            return "invalid_turn"
        s, cs, speaker, phrase, e, ce = turn.groups()
        start, end = int(s)*1000 + int(cs)*10, int(e)*1000 + int(ce)*10
        if not previous <= start < end <= duration_ms + 100 or start >= duration_ms:
            return "invalid_time"
        if speaker != "01" or not any(c.isalnum() for c in phrase):
            return "uncertain_turn"
        previous, pos = end, turn.end()
        text += phrase
    if not text or generated[pos:].strip():
        return "invalid_turn"
    for name, a, b in zip(("polarity","number","sign","unit","model"),_markers(draft),_markers(text)):
        if a != b:
            return name + "_conflict"
    return ""

