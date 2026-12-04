"""第 13 周扩展自测：覆盖下周验收新增能力（不改动原 test_week13_selfcheck.py）。

原脚本 6 项检查保持不变，本脚本额外验证：
    注册表 match()/最长前缀、normalize 大小写与标点、中英混合、
    无效输入的原因与补全建议、复合指令切分、贪心调度的不可执行原因解释。

运行：python test_week13_extended.py
期望：ALL 14 CHECKS PASSED!
"""
from parser_core import (
    DEFAULT_TEMPLATES,
    DEFAULT_VOCAB,
    ExecutionContext,
    GreedyScheduler,
    build_default_parser,
)


def run_checks() -> None:
    parser = build_default_parser()
    reg, trie = parser.registry, parser.trie

    compound_cn = "攻击史莱姆，捡起金币，使用红色药水，飞向月球，打开宝箱，使用蓝色药水"
    ctx = ExecutionContext(
        inventory={"红色药水"},
        locked_targets={"宝箱": "铜钥匙"},
        enforce_resources=True,
    )
    report = GreedyScheduler.schedule_with_report(parser.parse_compound(compound_cn), ctx)
    reasons = " | ".join(why for _, why in report.rejected)

    safe_bad = ["", "   ", "，。！", "飞向月球", "xyz_garbage", "usexxx"]
    no_crash = True
    for bad in safe_bad:
        try:
            c = parser.parse(bad)
            no_crash = no_crash and (not c.valid)
        except Exception:
            no_crash = False

    unknown = parser.parse("飞向月球")

    checks = [
        ("1. 指令模板数 >= 10（实际 %d 条）" % len(reg), len(reg) >= 10 and len(reg) == len(DEFAULT_TEMPLATES)),
        ("2. match() 与 lookup() 结果一致", reg.match("use") == reg.lookup("use") == ("use_item", 10)),
        ("3. 最长前缀匹配：'打开宝箱' 命中 '打开'", (reg.match_prefix("打开宝箱") or (None,))[0] == "打开"),
        ("4. Trie 词表规模统计正确", trie.size == len(set(DEFAULT_VOCAB)) and len(trie) == trie.size),
        ("5. normalize 清理标点并转小写", parser.normalize("  打开宝箱！ ") == "打开宝箱"
         and parser.normalize("USE RED POTION") == "use red potion"),
        ("6. 大写英文指令仍可解析", parser.parse("  USE RED POTION  ").action == "use_item"),
        ("7. 中英混合指令正确切分 target", parser.parse("使用 red potion").target == "red potion"
         and parser.parse("open 宝箱").target == "宝箱"),
        ("8. 英文粘连不会误判为有效", not parser.parse("usexxx").valid),
        ("9. 无效输入带原因码 / 提示 / 5 条补全建议", unknown.reason == "unknown_action"
         and bool(unknown.message) and len(unknown.suggestions) == 5),
        ("10. 中文复合指令切分为 6 条子指令", len(parser.parse_compound(compound_cn)) == 6),
        ("11. 英文 then / and 复合指令切分为 3 条", len(parser.parse_compound(
            "use red potion then open chest and go north")) == 3),
        ("12. 贪心调度给出三类不可执行原因", len(report.executed) == 3 and len(report.rejected) == 3
         and "未识别" in reasons and "锁定" in reasons and "缺少道具" in reasons),
        ("13. schedule() 向后兼容（首位仍为 use_item）", GreedyScheduler.schedule(
            [parser.parse(t) for t in ["攻击史莱姆", "使用红色药水", "打开宝箱"]])[0].action == "use_item"),
        ("14. 6 类异常输入全部安全返回、不抛异常", no_crash),
    ]

    passed = 0
    for title, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {title}")
        if ok:
            passed += 1
    print("-" * 60)
    if passed == len(checks):
        print(f"ALL {passed} CHECKS PASSED! Ready for Week 14 Acceptance.")
    else:
        raise SystemExit(f"{len(checks) - passed} check(s) failed.")


if __name__ == "__main__":
    run_checks()
