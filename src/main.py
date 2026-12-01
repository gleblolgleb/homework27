"""CLI: учебный конфигурационный язык варианта 27 преобразуется в JSON."""

import argparse
import sys
from pathlib import Path

from syntax import LanguageError
from translator import translate


def main():
    """Прочитать файл по ключу --input и вывести JSON в stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", required=True,
                        help="путь к входному файлу UTF-8")
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        result = translate(text)
    except (OSError, UnicodeError, LanguageError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
