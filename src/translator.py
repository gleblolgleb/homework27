"""Трансляция в JSON с точным сохранением десятичных чисел."""

import json
from decimal import Decimal

from evaluator import Evaluator
from syntax import parse_text


def encode_json(value):
    """Сформировать JSON для чисел, массивов и объекта констант."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, list):
        return "[" + ", ".join(map(encode_json, value)) + "]"
    pairs = [json.dumps(name) + ": " + encode_json(item)
             for name, item in value.items()]
    return "{" + ", ".join(pairs) + "}"


def translate(text):
    """Разобрать документ Lark, вычислить константы и вернуть JSON."""
    tree = parse_text(text)
    value = Evaluator().evaluate(tree)
    return encode_json(value)
