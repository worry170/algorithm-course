"""动手 4（验收版）：复合指令贪心调度 + 不可执行原因解释。

对应下周验收「必展能力 3 / 评分权重 20%」。
运行：python demo_04_greedy_scheduler.py

演示层次：
    ① 复合指令整句切分（中英文标点 + then / and / 然后）
    ② 基础贪心：按优先级排序（保留课程原始接口，便于对照讲解）
    ③ 增强调度：逐条给出「不可执行原因解释」（三类原因全覆盖）
    ④ 鲁棒性：空串 / 纯标点 / 乱码均安全返回，不抛异常
"""
from parser_core import ExecutionContext, GreedyScheduler, build_default_parser


def main() -> None:
    parser = build_default_parser()

    # 玩家一整句复合指令：既有合法指令，也有乱码、缺道具、上锁目标
    raw = "攻击史莱姆，捡起金币，使用红色药水，飞向月球，打开宝箱，使用蓝色药水"
    print("玩家复合指令：", raw)
    cmds = parser.parse_compound(raw)
    print("切分为 %d 条子指令：%s" % (len(cmds), [c.raw_text for c in cmds]))
    print()

    # ① 基础贪心：只按优先级排序（课程原始接口，自测第 6 项用的就是它）
    ordered = GreedyScheduler.schedule(cmds)
    print("① 基础贪心（仅按优先级降序，稳定排序）：")
    print("   ", " -> ".join(f"{c.raw_text}(P{c.priority})" for c in ordered))
    print()

    # ② 增强调度：加入执行上下文，给出不可执行原因解释
    ctx = ExecutionContext(
        inventory={"红色药水"},             # 背包里只有红色药水
        locked_targets={"宝箱": "铜钥匙"},  # 宝箱上锁，需铜钥匙
        enforce_resources=True,
    )
    report = GreedyScheduler.schedule_with_report(cmds, ctx)
    print("② 增强调度（贪心 + 不可执行原因解释）：")
    print(GreedyScheduler.format_report(report))
    print()

    # ③ 中英文连接词同样支持
    en = "use red potion then open chest and go north"
    print("③ 中英文复合切分：", en)
    print("   ->", [c.raw_text for c in parser.parse_compound(en)])
    print()

    # ④ 鲁棒性：异常输入逐条给出解释，不崩溃
    print("④ 异常输入友好提示（不抛异常）：")
    for bad in ["", "   ", "，。！", "飞向月球", "xyz_garbage"]:
        print("   ", parser.explain(bad))


if __name__ == "__main__":
    main()
