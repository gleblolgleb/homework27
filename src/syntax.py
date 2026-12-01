"""Синтаксический разбор учебного языка специализированным Lark."""

from pathlib import Path

from lark import Lark, UnexpectedInput


class LanguageError(ValueError):
    """Ошибка синтаксиса или вычисления учебной конфигурации."""


def create_parser():
    """Прочитать грамматику варианта 27 и создать LALR-парсер."""
    path = Path(__file__).with_name("grammar.lark")
    return Lark(path.read_text(encoding="utf-8"), parser="lalr",
                propagate_positions=True, maybe_placeholders=False)


def parse_text(text):
    """Проверить весь вход и вернуть дерево либо позицию ошибки."""
    try:
        return create_parser().parse(text)
    except UnexpectedInput as error:
        message = (f"Синтаксическая ошибка: строка {error.line}, "
                   f"столбец {error.column}.\n{error.get_context(text)}")
        raise LanguageError(message) from error
