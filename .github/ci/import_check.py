"""CI 用的导入检查：确认 tbpu 包与 table 方案能在纯 Python 下导入。"""

import os
import sys
import types

sys.path.insert(0, os.path.join(os.getcwd(), "UmiOCR-data", "py_src"))

if "umi_log" not in sys.modules:
    fake = types.ModuleType("umi_log")

    class _L:
        def debug(self, *a, **k):
            pass

        info = warning = error = debug

    fake.logger = _L()
    sys.modules["umi_log"] = fake

from ocr.tbpu import getParser  # noqa: E402
from ocr.tbpu.parser_tools import table_parse  # noqa: E402

parser = getParser("table")
print("table parser:", type(parser).__name__)
print("parseTables callable:", callable(table_parse.parseTables))
