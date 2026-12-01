"""Проверки всех конструкций варианта 27 и интерфейса CLI."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from syntax import LanguageError
from translator import translate


class LanguageTests(unittest.TestCase):
    """Проверить синтаксис, константы и вложенные значения."""

    def test_numbers(self):
        """Принять все варианты заданной десятичной формы чисел."""
        for text, expected in (("0.0", "0.0"), ("12.", "12"),
                               ("001.250", "1.250"), ("٣.٥", "3.5")):
            with self.subTest(text=text):
                self.assertEqual(translate(text), expected)
        text = "123456789012345678901234567890.1234567890123456789"
        self.assertEqual(json.loads(translate(text), parse_float=Decimal),
                         Decimal(text))

    def test_arrays(self):
        """Поддержать пустые, одноэлементные и вложенные массивы."""
        cases = (("<<>>", []), ("<<1.>>", [1]),
                 ("<<1., <<2.5, <<>>, <<3.>>>>, 4.>>",
                  [1, [2.5, [], [3]], 4]))
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(json.loads(translate(text)), expected)

    def test_comments(self):
        """Игнорировать оба вида комментариев внутри и вне массивов."""
        text = ("# начало\nvar a /+ между токенами +/ := 1.\n"
                "var b := <<@[a], # элемент\n"
                "/+ многострочный\n# не отдельный комментарий +/ 2.>>\n"
                "@[b] # конец")
        self.assertEqual(json.loads(translate(text)), [1, 2])

    def test_constants(self):
        """Вычислить ссылки на числа, массивы и другие константы."""
        text = ("var a := 2.5 var b := <<@[a], <<@[a]>>>> "
                "var c := @[b] <<@[b], @[c]>>")
        self.assertEqual(json.loads(translate(text)),
                         [[2.5, [2.5]], [2.5, [2.5]]])
        self.assertEqual(json.loads(translate("var a := 1. var b := @[a]")),
                         {"a": 1, "b": 1})

    def test_invalid_syntax(self):
        """Отклонить незаданные типы и поврежденные конструкции."""
        cases = ("", "# only comment", "1", "-1.0", ".5", "1.2e3",
                 '"hello"', "true", "var A := 1.", "var a1 := 1.",
                 "var a_b := 1.", "var a = 1.", "varx := 1.",
                 "<<1. 2.>>", "<<1.,>>", "<<,1.>>", "<<1.",
                 "[1.]", "<<var a := 1.>>", "@[a", "@a]",
                 "/+ unclosed", "1. ;", "1. 2.")
        for text in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(LanguageError, "строка"):
                    translate(text)

    def test_semantic_errors(self):
        """Обнаружить неизвестные, будущие и повторные константы."""
        cases = ("@[missing]", "var a := @[b] var b := 1.",
                 "var a := @[a]", "var a := 1. var a := 2.",
                 "<<1., <<@[missing]>>>>")
        for text in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(LanguageError, "строка"):
                    translate(text)

    def test_documents_are_independent(self):
        """Не переносить объявленные константы между трансляциями."""
        translate("var a := 1.")
        with self.assertRaises(LanguageError):
            translate("@[a]")

    def test_two_domains(self):
        """Сверить два предметных примера с независимыми ожиданиями."""
        cases = {
            "laboratory": [24.5, [[21, 22.75, 23], [19.5, 20.25], [24.5]]],
            "budget": [1500, [[12000.5, 13200, 12750.25, 14000],
                              [8000, 8100.5, 8250, 8400]]],
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                text = (ROOT / "examples" / f"{name}.conf").read_text("utf-8")
                self.assertEqual(json.loads(translate(text)), expected)


    def test_value_types_at_multiple_depths(self):
        """Проверить каждый вид значения внутри массивов и объявлений."""
        prefix = "var number := 2.5 var items := <<1., <<2.>>>> "
        cases = (("0.0", 0), ("12.", 12), ("<<>>", []),
                 ("<<1., <<2.>>>>", [1, [2]]),
                 ("@[number]", 2.5), ("@[items]", [1, [2]]))
        for expression, expected in cases:
            for depth in range(6):
                with self.subTest(expression=expression, depth=depth):
                    value, result = expression, expected
                    for _ in range(depth):
                        value, result = "<<" + value + ">>", [result]
                    self.assertEqual(json.loads(translate(prefix + value)),
                                     result)
                    declaration = prefix + "var result := " + value
                    self.assertEqual(json.loads(translate(
                        declaration + " @[result]")), result)

    def test_comments_between_nested_tokens(self):
        """Оба вида комментариев разрешены между токенами вложенных форм."""
        comments = ("# комментарий /+ не блок\n",
                    "/+ блок\n# строка с << и @[name]\n+/", "/++/")
        for comment in comments:
            with self.subTest(comment=comment):
                parts = ("var", "a", ":=", "<<", "1.", ",", "<<", "2.",
                         ">>", ">>", "<<", "@[", "a", "]", ">>")
                source = comment.join(parts)
                self.assertEqual(json.loads(translate(source)), [[1, [2]]])

    def test_constant_aliases_and_export(self):
        """Ссылки на вложенные массивы вычисляются и без итогового значения."""
        source = ("var a := <<1., <<>>>> var b := @[a] "
                  "var c := <<@[b], <<@[a]>>>>")
        self.assertEqual(json.loads(translate(source)), {
            "a": [1, []], "b": [1, []],
            "c": [[1, []], [[1, []]]],
        })

    def test_invalid_constructs_at_multiple_depths(self):
        """Недопустимые конструкции не становятся допустимыми в массиве."""
        cases = ("1", "-1.0", ".5", "1.e2", '"text"', "true",
                 "@[A]", "@[a1]", "@[a_b]", "@[]", "<<1.,>>",
                 "var a := 1.", "/+ unclosed")
        for source in cases:
            for depth in range(1, 5):
                with self.subTest(source=source, depth=depth):
                    text = "<<" * depth + source + ">>" * depth
                    with self.assertRaises(LanguageError):
                        translate(text)

    def test_unknown_reference_in_nested_declaration(self):
        """Ошибки вычисления обнаруживаются на разных уровнях объявления."""
        for depth in range(1, 6):
            with self.subTest(depth=depth):
                nested = "<<" * depth + "@[missing]" + ">>" * depth
                with self.assertRaisesRegex(LanguageError, "missing"):
                    translate("var a := " + nested + " @[a]")

    def test_line_endings_and_tabs(self):
        """Комментарии и вложенные ссылки работают с LF и Windows CRLF."""
        source = ("# начало\nvar a := 1.\n/+ блок\nкомментария +/\n"
                  "var b := <<@[a], <<2.>>>>\n@[b]\n")
        for ending in ("\n", "\r\n"):
            with self.subTest(ending=repr(ending)):
                text = source.replace("\n", ending).replace(" ", "\t")
                self.assertEqual(json.loads(translate(text)), [1, [2]])

    def test_deep_nesting(self):
        """Проверить 40 уровней массивов со ссылкой на константу."""
        depth = 40
        text = "var a := 1.25 " + "<<" * depth + "@[a]" + ">>" * depth
        expected = 1.25
        for _ in range(depth):
            expected = [expected]
        self.assertEqual(json.loads(translate(text)), expected)


class CliTests(unittest.TestCase):
    """Проверить настоящий запуск процесса, stdout, stderr и коды."""

    def run_cli(self, arguments):
        """Запустить приложение с наследованием установленного Lark."""
        return subprocess.run(
            [sys.executable, str(ROOT / "src/main.py"), *arguments],
            capture_output=True, text=True, encoding="utf-8",
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )

    def test_success(self):
        """Путь принимается по ключу, stdout содержит только JSON."""
        path = ROOT / "examples/laboratory.conf"
        result = self.run_cli(["--input", str(path)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)[0], 24.5)

    def test_missing_argument_and_file(self):
        """Недостающий ключ и отсутствующий файл завершаются ошибкой."""
        for arguments in ([], ["--input", "nonexistent.conf"]):
            with self.subTest(arguments=arguments):
                result = self.run_cli(arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr)

    def test_invalid_file(self):
        """Не выводить частичный JSON или traceback при ошибках."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.conf"
            for data in (b"var a := 1.\n<<", b"@[missing]", b"\xff"):
                with self.subTest(data=data):
                    path.write_bytes(data)
                    result = self.run_cli(["-i", str(path)])
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)


    def test_nested_document_through_short_option(self):
        """Проверить CLI для вложенного документа и пути с пробелами."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested configuration.conf"
            source = ("# header\r\nvar a := 2.5\r\n"
                      "var b := <<@[a], /+ block +/ <<1., <<>>>>>>\r\n"
                      "<<@[b], @[a]>>")
            path.write_bytes(source.encode("utf-8"))
            result = self.run_cli(["-i", str(path)])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(json.loads(result.stdout),
                             [[2.5, [1, []]], 2.5])


if __name__ == "__main__":
    unittest.main()
