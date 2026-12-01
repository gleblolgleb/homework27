"""Вычисление констант и значений дерева Lark на этапе трансляции."""

from decimal import Decimal

from syntax import LanguageError


class Evaluator:
    """Вычислить документ в порядке объявления констант."""

    def __init__(self):
        """Создать отдельную таблицу констант для одного документа."""
        self.constants = {}

    def evaluate(self, node):
        """Вызвать обработчик узла разобранного дерева."""
        return getattr(self, str(node.data))(node)

    def start(self, node):
        """Вернуть итоговое значение или объект объявленных констант."""
        result = self.constants
        for child in node.children:
            value = self.evaluate(child)
            if child.data != "declaration":
                result = value
        return result

    def declaration(self, node):
        """Вычислить и однократно объявить константу."""
        name, expression = node.children
        if str(name) in self.constants:
            self.fail(node, f"Повторное объявление константы {name}.")
        value = self.evaluate(expression)
        self.constants[str(name)] = value
        return value

    def number(self, node):
        """Преобразовать десятичное число без потери точности."""
        return Decimal(str(node.children[0]))

    def array(self, node):
        """Вычислить все элементы массива, включая вложенные."""
        return [self.evaluate(child) for child in node.children]

    def reference(self, node):
        """Подставить значение ранее объявленной константы."""
        name = str(node.children[0])
        if name not in self.constants:
            self.fail(node, f"Неизвестная константа {name}.")
        return self.constants[name]

    def fail(self, node, message):
        """Сообщить семантическую ошибку с координатами исходного текста."""
        position = f"строка {node.meta.line}, столбец {node.meta.column}"
        raise LanguageError(f"{message} ({position})")
