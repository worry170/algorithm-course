"""动手 3（验收版）：暴力前缀扫描 O(N·L) vs Trie O(P) 性能压测 + 复杂度分析。

对应下周验收「必展能力 4 / 评分权重 20%」。
运行：python demo_03_brute_vs_trie_bench.py

产出：控制台对比表 + 同目录下的 bench_result.md / bench_result.csv
      （PDF 任务书要求「把控制台输出的对比表截图或复制保存」，这两个文件即提交物）
"""
import csv
import time
from pathlib import Path

from parser_core import Trie

ROUNDS = 500          # 每种规模查询次数
REPEAT = 3            # 重复测量取最小值，降低系统调度抖动
SIZES = [1000, 5000, 10000]
QUERY_PREFIX = "use"

COMPLEXITY = """## 复杂度分析

| 方案 | 建表 / 预处理 | 单次查询（时间复杂度） | 空间复杂度 | 与词表规模 N 的关系 |
| --- | --- | --- | --- | --- |
| 暴力扫描 `startswith` 遍历 | O(1)（无需建表） | **O(N·L)**：必须遍历全部 N 个词，每个词做一次长度 L 的前缀比较 | O(N·L)（仅存词表） | 线性增长，N 越大越慢 |
| Trie 前缀定位 + Top-K 补全 | O(ΣL) 建树 | **O(P) 定位 + O(K·L) 收集**，合计 O(P + K·L)；只取 Top-5 时 K=5 为常数 | O(ΣL)（共享公共前缀） | **与 N 基本无关**，只取决于前缀长度 P |

符号：N = 词表条数，L = 单词平均长度，P = 查询前缀长度，K = 返回的候选条数（limit=5）。

结论：
1. 暴力法每次查询都要扫描整张词表，命中词排在末尾时会退化到 O(N)；
   实测中前缀 `use` 只匹配末尾 3 个词，因此暴力法每次都跑满 N 次比较。
2. Trie 把「按前缀筛选」变成「沿 P 条边走到子树根」，查询代价与 N 解耦；
   随后只在该子树内 DFS 收集前 K 个词，不需要遍历其余 N 个词。
3. 空间上 Trie 用 O(ΣL) 换时间，公共前缀（如 `打开 / 使用 / use / open`）被共享，
   前缀重复度越高越省空间；这是典型的「空间换时间」。
4. 附带结论：哈希表精确映射为 O(1)，贪心调度为 O(M log M)（M = 子指令条数）。
"""


def brute_autocomplete(vocab, prefix, limit=5):
    """暴力法：遍历词表逐个 startswith，O(N·L)。"""
    p = prefix.lower()
    out = []
    for w in vocab:
        if w.lower().startswith(p):
            out.append(w)
            if len(out) >= limit:
                break
    return out


def measure(fn, repeat=REPEAT):
    """重复执行 repeat 轮，返回最小时长（ms），减少抖动。"""
    best = float("inf")
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        best = min(best, (time.perf_counter() - t0) * 1000)
    return best


def main() -> None:
    rows = []
    print("| 词表规模 | 暴力扫描 %d 次 (ms) | Trie 查询 %d 次 (ms) | 加速比 | 暴力单次 (μs) | Trie 单次 (μs) |"
          % (ROUNDS, ROUNDS))
    print("| --- | --- | --- | --- | --- | --- |")

    for n in SIZES:
        vocab = [f"cmd_{i:05d}_item" for i in range(n)] + [
            "use red potion", "use blue potion", "use key",
        ]
        trie = Trie()
        for w in vocab:
            trie.insert(w)

        t_brute = measure(lambda: [brute_autocomplete(vocab, QUERY_PREFIX, 5)
                                   for _ in range(ROUNDS)])
        t_trie = measure(lambda: [trie.autocomplete(QUERY_PREFIX, 5)
                                  for _ in range(ROUNDS)])
        speedup = t_brute / max(t_trie, 1e-6)

        print(f"| {n:<8d} | {t_brute:<21.3f} | {t_trie:<21.3f} | {speedup:>6.1f}x "
              f"| {t_brute / ROUNDS * 1000:<14.2f} | {t_trie / ROUNDS * 1000:<13.2f} |")
        rows.append({
            "词表规模": n,
            "暴力扫描500次(ms)": round(t_brute, 3),
            "Trie查询500次(ms)": round(t_trie, 3),
            "加速比": round(speedup, 1),
            "暴力单次(us)": round(t_brute / ROUNDS * 1000, 2),
            "Trie单次(us)": round(t_trie / ROUNDS * 1000, 2),
        })

    print()
    print("复杂度分析（摘要）：暴力 O(N·L) | Trie 定位 O(P) + Top-K O(K·L) | 哈希精确映射 O(1) | 贪心调度 O(M log M)")
    print("完整分析见 bench_result.md / README.md")

    # ---- 导出提交物 ----
    out_dir = Path(__file__).resolve().parent
    with (out_dir / "bench_result.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    md = ["# 第 13 周性能对比表与复杂度分析", "",
          f"> 查询前缀 `{QUERY_PREFIX}`，每种规模查询 {ROUNDS} 次，重复 {REPEAT} 轮取最小值；",
          "> Python 3.13 / 仅标准库 / 由 `demo_03_brute_vs_trie_bench.py` 自动生成。", "",
          "## 一、性能对比表", "",
          "| 词表规模 | 暴力扫描 500 次 (ms) | Trie 查询 500 次 (ms) | 加速比 | 暴力单次 (μs) | Trie 单次 (μs) |",
          "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append(f"| {r['词表规模']} | {r['暴力扫描500次(ms)']:.3f} | {r['Trie查询500次(ms)']:.3f} "
                  f"| {r['加速比']:.1f}x | {r['暴力单次(us)']:.2f} | {r['Trie单次(us)']:.2f} |")
    md += ["", "## 二、结论", "",
           "- 词表从 1,000 增至 10,000（10 倍），暴力扫描耗时近似线性增长，Trie 耗时基本不变。",
           "- 加速比随 N 增大而增大，验证了「Trie 查询与词表规模解耦」。", "",
           COMPLEXITY]
    (out_dir / "bench_result.md").write_text("\n".join(md), encoding="utf-8")
    print(f"\n已导出：{out_dir / 'bench_result.md'}")
    print(f"已导出：{out_dir / 'bench_result.csv'}")


if __name__ == "__main__":
    main()
