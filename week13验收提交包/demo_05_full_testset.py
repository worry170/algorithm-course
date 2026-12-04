"""动手 5（验收版）：29 条中英文测试指令集 + 一键全量解析。

对应任务书「产出清单 2：至少 20 条中英文测试指令集」与「观测清单」。
运行：python demo_05_full_testset.py
产出：同目录 testset_week13.md / testset_week13.csv（可直接作为验收提交物）
"""
import csv
from pathlib import Path
from typing import List, Tuple

from parser_core import build_default_parser

# (输入指令, 分组, 期望是否解析成功)
CASES: List[Tuple[str, str, bool]] = [
    # --- A. 中文有效指令（8 条）---
    ("打开宝箱", "中文有效", True),
    ("使用红色药水", "中文有效", True),
    ("攻击史莱姆", "中文有效", True),
    ("捡起金币", "中文有效", True),
    ("查看地图", "中文有效", True),
    ("装备铁剑", "中文有效", True),
    ("施放火球术", "中文有效", True),
    ("防御哥布林", "中文有效", True),
    # --- B. 英文有效指令（8 条）---
    ("use red potion", "英文有效", True),
    ("open chest", "英文有效", True),
    ("attack slime", "英文有效", True),
    ("go north", "英文有效", True),
    ("look map", "英文有效", True),
    ("equip sword", "英文有效", True),
    ("cast fireball", "英文有效", True),
    ("drop rag", "英文有效", True),
    # --- C. 中英混合 / 带空格 / 标点 / 大小写（7 条）---
    ("攻击 史莱姆", "中英混合", True),
    ("使用 red potion", "中英混合", True),
    ("open 宝箱", "中英混合", True),
    ("打开宝箱！", "标点容错", True),
    ("  USE RED POTION  ", "大小写容错", True),
    ("捡起，金币", "标点容错", True),
    ("attack  goblin", "多空格容错", True),
    # --- D. 无效 / 边界输入（6 条，均应安全返回 valid=False）---
    ("", "空输入", False),
    ("   ", "空输入", False),
    ("，。！", "空输入", False),
    ("飞向月球", "未识别动词", False),
    ("xyz_garbage", "乱码", False),
    ("usexxx", "英文粘连", False),
]


def main() -> None:
    parser = build_default_parser()
    rows = []
    matched = 0

    print("=" * 78)
    print("第 13 周测试指令集：%d 条（中文 %d / 英文 %d / 混合与边界 %d）" % (
        len(CASES),
        sum(1 for _, g, _ in CASES if g == "中文有效"),
        sum(1 for _, g, _ in CASES if g == "英文有效"),
        sum(1 for _, g, _ in CASES if g not in ("中文有效", "英文有效")),
    ))
    print("=" * 78)
    print(f"{'#':<3} {'分组':<10} {'输入':<20} {'实测':<6} {'action':<10} {'target':<12} {'P':<3} 提示 / 补全建议")
    print("-" * 78)

    for i, (text, group, expected) in enumerate(CASES, 1):
        cmd = parser.parse(text)
        ok = cmd.valid == expected
        matched += ok
        note = "" if cmd.valid else (
            cmd.message if len(cmd.message) < 26 else cmd.message[:24] + "…"
        )
        if not cmd.valid and cmd.suggestions:
            note = "建议：" + "、".join(cmd.suggestions[:3]) + "…"
        print(f"{i:<3} {group:<10} {repr(text):<20} "
              f"{('OK' if cmd.valid else 'MISS'):<6} {cmd.action:<10} "
              f"{cmd.target or '-':<12} {cmd.priority if cmd.valid else '-':<3} {note}")
        rows.append({
            "序号": i, "输入": repr(text), "分组": group,
            "期望": "有效" if expected else "无效",
            "实测": "有效" if cmd.valid else "无效",
            "是否符合预期": "是" if ok else "否",
            "action": cmd.action, "target": cmd.target,
            "priority": cmd.priority if cmd.valid else "",
            "原因/建议": note,
        })

    print("-" * 78)
    print(f"符合预期：{matched}/{len(CASES)}    有效指令：{sum(1 for r in rows if r['实测'] == '有效')}    "
          f"无效指令：{sum(1 for r in rows if r['实测'] == '无效')}")
    if matched != len(CASES):
        raise SystemExit("存在不符合预期的用例，请检查。")
    print("全部用例符合预期。")

    # ---- 导出提交物 ----
    out_dir = Path(__file__).resolve().parent
    with (out_dir / "testset_week13.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    md = [
        "# 第 13 周中英文测试指令集（%d 条）" % len(CASES), "",
        "> 由 `demo_05_full_testset.py` 自动生成；`有效` 指解析为结构化 Command 对象。", "",
        "| # | 输入 | 分组 | 期望 | 实测 | 符合预期 | action | target | priority |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        md.append(f"| {r['序号']} | {r['输入']} | {r['分组']} | {r['期望']} | {r['实测']} "
                  f"| {r['是否符合预期']} | {r['action']} | {r['target'] or '-'} "
                  f"| {r['priority'] or '-'} |")
    md += ["", f"**汇总**：{matched}/{len(CASES)} 条符合预期，全部输入均安全返回、无异常抛出。", "",
           "覆盖：中文有效 8 条、英文有效 8 条、中英混合/标点/大小写 7 条、无效与边界 6 条。"]
    (out_dir / "testset_week13.md").write_text("\n".join(md), encoding="utf-8")

    print(f"已导出：{out_dir / 'testset_week13.md'}")
    print(f"已导出：{out_dir / 'testset_week13.csv'}")


if __name__ == "__main__":
    main()
