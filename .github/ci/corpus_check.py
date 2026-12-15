"""在 Umi-OCR 的表格解析器上跑 Screen Command 的冻结语料（固定提交）。

用法：python corpus_check.py <umi 仓库根目录> <table_corpus 目录>
"""

import hashlib
import json
import os
import re
import sys
import types

umi_root, corpus_dir = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(umi_root, "UmiOCR-data", "py_src"))

if "umi_log" not in sys.modules:
    fake = types.ModuleType("umi_log")

    class _L:
        def debug(self, *a, **k):
            pass

        info = warning = error = debug

    fake.logger = _L()
    sys.modules["umi_log"] = fake

from ocr.tbpu.parser_tools.line_preprocessing import linePreprocessing  # noqa: E402
from ocr.tbpu.parser_tools.table_parse import parseTables  # noqa: E402

fix_dir = os.path.join(corpus_dir, "fixtures")
manifest = json.load(open(os.path.join(corpus_dir, "manifest.json"), encoding="utf-8"))

# 1) 冻结指纹：和 manifest 生成时一样的算法
digest = hashlib.sha256()
for name in sorted(os.listdir(fix_dir)):
    if name.endswith(".json"):
        data = json.load(open(os.path.join(fix_dir, name), encoding="utf-8"))
        digest.update(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8"))
assert digest.hexdigest() == manifest["sha256"], "语料指纹不一致：%s" % digest.hexdigest()
assert manifest["count"] == 102 and manifest["real"] == 30, manifest


def norm(grid):
    return [[re.sub(r"\s+", " ", c).strip() for c in row] for row in grid]


tables = prose = prose_fp = struct_ok = cell_hit = cell_total = text_ok = text_total = 0
for name in sorted(os.listdir(fix_dir)):
    if not name.endswith(".json"):
        continue
    fx = json.load(open(os.path.join(fix_dir, name), encoding="utf-8"))
    blocks = [
        {"box": [list(p) for p in b["box"]], "score": b.get("score", 0.9), "text": b["text"]}
        for b in fx["blocks"]
    ]
    if not blocks:  # 空样本：没有块就不会有表
        if fx["kind"] in ("table", "mixed"):
            tables += 1
            struct_ok += 1
        elif fx["kind"] == "prose":
            prose += 1
        continue
    # 与 Table.run 一致：表格方案用 2.0 的宽高比（单字格不按竖排估角度）
    pre = linePreprocessing(blocks, minVerticalRatio=2.0)
    items = [(tb["normalized_bbox"], tb["text"]) for tb in pre]
    res = parseTables(items)
    detected = [] if not res else [[t["header"]] + t["rows"] for t in res["tables"]]
    joined = "".join("".join(r) for g in detected for r in g)
    for b in fx["blocks"]:
        text_total += 1
        text_ok += b["text"] in joined
    if fx["kind"] == "prose":
        prose += 1
        prose_fp += bool(detected)
        continue
    if fx["kind"] not in ("table", "mixed"):
        continue
    tables += 1
    expected = [norm([t["header"]] + t["rows"]) for t in fx["tables"]]
    struct_ok += [norm(g) for g in detected] == expected
    for i in range(max(len(expected), len(detected))):
        exp = expected[i] if i < len(expected) else []
        det = detected[i] if i < len(detected) else []
        cell_total += max(sum(len(r) for r in exp), sum(len(r) for r in det))
        for r in range(max(len(exp), len(det))):
            er = exp[r] if r < len(exp) else []
            dr = det[r] if r < len(det) else []
            for c in range(max(len(er), len(dr))):
                if c < len(er) and c < len(dr) and er[c] == dr[c]:
                    cell_hit += 1

print("表格样本 %d：结构完全匹配 %d，单元格 %d/%d" % (tables, struct_ok, cell_hit, cell_total))
print("正文样本 %d：误判 %d" % (prose, prose_fp))
print("原始文本保留 %d/%d" % (text_ok, text_total))
assert tables == 87 and struct_ok == 87, "结构回归"
assert cell_hit == cell_total == 1301, "单元格回归"
assert prose_fp == 0 and text_ok == text_total, "正文/文本回归"
print("corpus OK")
