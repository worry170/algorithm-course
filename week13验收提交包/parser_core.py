"""HeroDungeon M5 玩家指令解析器核心模块（零依赖，仅使用 Python 标准库）。

第 14 周现场验收「4 项必展能力」与本模块的对应关系：

    1. 哈希指令模板映射（单条指令 -> Command） ...... CommandRegistry / CommandParser.parse
    2. Trie 前缀自动补全（Top-5 候选） ............... Trie.autocomplete
    3. 复合指令贪心调度 + 不可执行原因解释 ........... CommandParser.parse_compound
                                                    GreedyScheduler.schedule_with_report
    4. 暴力 vs Trie 性能对比表 + 复杂度分析 ........... demo_03 / README.md

设计约束：**完全向后兼容**。test_week13_selfcheck.py 的 6 项检查、demos 01~04
的原有调用方式均不改变；新增能力全部以「新增方法 / 新增带默认值的字段」提供。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


# ============================================================ 1. 数据结构


@dataclass
class Command:
    """一条玩家指令的解析结果。

    valid=True  : action / target / priority 有效，可进入调度队列。
    valid=False : reason 为结构化原因码，message 为面向玩家的中文提示，
                  suggestions 为 Trie 给出的补全建议（始终不抛异常）。
    """

    raw_text: str
    action: str
    target: str = ""
    priority: int = 1
    valid: bool = True
    suggestions: List[str] = field(default_factory=list)
    # --- 以下为验收新增字段，全部带默认值，不影响旧的位置参数调用 ---
    reason: str = ""    # empty_input / unknown_action / missing_item / locked_target
    message: str = ""   # 人类可读的「不可执行原因」

    def explain(self) -> str:
        """返回一行人类可读说明，供现场演示打印。"""
        if self.valid:
            return f"可执行：{self.action}(target='{self.target or '-'}')，优先级 {self.priority}"
        return f"不可执行：{self.message or self.reason or '未识别的指令'}"


# ============================================================ 2. Trie 前缀树


class TrieNode:
    """前缀树节点。children: 字符 -> 子节点；is_end / word 标记一个完整单词。"""

    def __init__(self) -> None:
        self.children: Dict[str, "TrieNode"] = {}
        self.is_end: bool = False
        self.word: Optional[str] = None


class Trie:
    """前缀树。

    复杂度：insert O(L)；前缀定位 O(P)；autocomplete O(P + 访问节点数)，
    在只取 Top-K 时近似 O(P + K·L)，与词表总规模 N 无关。
    L = 单词长度，P = 前缀长度，K = 返回条数。
    """

    def __init__(self) -> None:
        self.root = TrieNode()
        self._size = 0

    def insert(self, word: str) -> None:
        """插入一个单词（大小写不敏感建索引，返回时保留原始拼写）。"""
        w = word.strip()
        if not w:
            return
        node = self.root
        for ch in w.lower():
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        if not node.is_end:
            self._size += 1
        node.is_end = True
        node.word = w

    def _find_node(self, prefix: str) -> Optional[TrieNode]:
        node = self.root
        for ch in prefix.strip().lower():
            if ch not in node.children:
                return None
            node = node.children[ch]
        return node

    def starts_with(self, prefix: str) -> bool:
        """是否存在以 prefix 开头的单词，O(P)。"""
        return self._find_node(prefix) is not None

    def autocomplete(self, prefix: str, limit: int = 5) -> List[str]:
        """返回最多 limit 个以 prefix 开头的单词（按字典序，Top-K）。"""
        start_node = self._find_node(prefix)
        if start_node is None:
            return []
        results: List[str] = []

        def dfs(curr: TrieNode) -> None:
            if len(results) >= limit:
                return
            if curr.is_end and curr.word is not None:
                results.append(curr.word)
            for ch in sorted(curr.children.keys()):
                dfs(curr.children[ch])
                if len(results) >= limit:
                    return

        dfs(start_node)
        return results

    @property
    def size(self) -> int:
        """已插入的不同单词数量。"""
        return self._size

    def __len__(self) -> int:
        return self._size

    def words(self) -> List[str]:
        """按字典序返回全部单词，便于测试与统计。"""
        out: List[str] = []

        def dfs(node: TrieNode) -> None:
            if node.is_end and node.word is not None:
                out.append(node.word)
            for ch in sorted(node.children):
                dfs(node.children[ch])

        dfs(self.root)
        return out


# ============================================================ 3. 哈希指令注册表


class CommandRegistry:
    """哈希表指令模板注册表：动词模板 -> (action, priority)，精确查询 O(1)。"""

    def __init__(self) -> None:
        self._table: Dict[str, Tuple[str, int]] = {}
        self._by_len: List[str] = []  # 按长度降序缓存，供最长前缀匹配使用

    def register(self, keyword: str, action: str, priority: int = 1) -> None:
        """注册（或覆盖）一条指令模板。"""
        key = keyword.strip().lower()
        if not key:
            return
        self._table[key] = (action, priority)
        self._by_len = sorted(self._table, key=len, reverse=True)

    def lookup(self, keyword: str) -> Optional[Tuple[str, int]]:
        """精确哈希查找，O(1)。"""
        return self._table.get(keyword.strip().lower())

    def match(self, keyword: str) -> Optional[Tuple[str, int]]:
        """任务书要求的 match() 接口，语义等价于 lookup()。"""
        return self.lookup(keyword)

    def match_prefix(self, text: str) -> Optional[Tuple[str, str, int]]:
        """最长前缀匹配，返回 (命中的模板, action, priority)。

        用于「中文无空格指令」：如「打开宝箱」-> 命中「打开」。
        按模板长度降序尝试，保证「打开」优先于「打」这类短模板。
        """
        s = text.strip().lower()
        for key in self._by_len:
            if s.startswith(key):
                action, prio = self._table[key]
                return key, action, prio
        return None

    @property
    def keywords(self) -> List[str]:
        return list(self._table.keys())

    def items(self) -> List[Tuple[str, str, int]]:
        """返回 [(模板, action, priority), ...]，便于展示与统计。"""
        return [(k, a, p) for k, (a, p) in self._table.items()]

    def __len__(self) -> int:
        return len(self._table)


# ============================================================ 4. 统一指令解析器


# 无任何前缀候选时给玩家的常用指令示例，保证「无效输入也一定有补全建议」。
POPULAR_COMMANDS: List[str] = [
    "使用红色药水", "打开宝箱", "攻击史莱姆", "捡起金币", "查看地图",
]

# 复合指令分隔符：中英文标点 + 连接词。
COMPOUND_SEP = re.compile(
    r"[,，;；、]|\s*然后\s*|\s*接着\s*|\s+then\s+|\s+and\s+",
    re.IGNORECASE,
)
# 中文字符判定：区分「英文按空格切分」与「中文按前缀匹配」两条路径。
HAS_CJK = re.compile(r"[\u4e00-\u9fff]")


class CommandParser:
    """统一指令解析器：整合哈希注册表 + Trie 自动补全。

    解析流程（三种路径，均不抛异常）：
      ① normalize：去首尾空格、把常见标点替换为空格、转小写、压缩连续空格
      ② 英文 / 带空格指令：按空格取首词做 O(1) 精确哈希查表
      ③ 中文无空格指令：按注册表模板做最长前缀匹配（默认取 2 字动词）
      ④ 全部未命中：返回 valid=False + reason/message + Trie 补全建议
    """

    PUNCT = "，。！？,.!?;；、"

    def __init__(self, registry: CommandRegistry, trie: Trie) -> None:
        self.registry = registry
        self.trie = trie

    def normalize(self, text: str) -> str:
        """清理多余空格与标点，并统一转小写（PDF Bug 自查第 1 条）。"""
        cleaned = text.strip().lower()
        for ch in self.PUNCT:
            cleaned = cleaned.replace(ch, " ")
        return " ".join(cleaned.split())

    def _suggestions(self, norm: str) -> List[str]:
        """逐级缩短前缀求 Top-5；仍无候选则返回热门指令示例。"""
        for width in (2, 1):
            if len(norm) >= width:
                cands = self.trie.autocomplete(norm[:width], limit=5)
                if cands:
                    return cands
        return list(POPULAR_COMMANDS[:5])

    def parse(self, raw_text: str) -> Command:
        """单条指令 -> Command。任何输入都安全返回，绝不抛异常。"""
        norm = self.normalize(raw_text)
        if not norm:
            return Command(
                raw_text=raw_text, action="invalid", valid=False,
                reason="empty_input",
                message="指令为空（或仅含标点），请输入如「打开宝箱」「use red potion」",
                suggestions=list(POPULAR_COMMANDS[:5]),
            )

        # ① 英文 / 带空格指令：首词精确查哈希表
        parts = norm.split(" ", 1)
        hit = self.registry.lookup(parts[0])
        if hit:
            action, prio = hit
            target = parts[1].strip() if len(parts) > 1 else ""
            return Command(raw_text=raw_text, action=action, target=target,
                           priority=prio, valid=True)

        # ② 中文无空格指令：最长动词前缀匹配（兼容「前 2 个字」的课堂约定）
        if " " not in norm and HAS_CJK.search(norm):
            pref = self.registry.match_prefix(norm)
            if pref:
                key, action, prio = pref
                return Command(raw_text=raw_text, action=action,
                               target=norm[len(key):].strip(), priority=prio,
                               valid=True)

        # ③ 未命中：明确提示 + 补全建议
        head = norm[:2]
        return Command(
            raw_text=raw_text, action="unknown", valid=False,
            reason="unknown_action",
            message=f"未识别的指令「{raw_text.strip()}」：找不到动词「{head}」对应的模板",
            suggestions=self._suggestions(norm),
        )

    def parse_compound(self, text: str) -> List[Command]:
        """复合指令 -> List[Command]。

        把「攻击史莱姆，捡起金币，使用红色药水」这类一整句按标点 / 连接词
        切成多条子指令后逐条解析，供贪心调度器一次性处理。
        """
        pieces = [p.strip() for p in COMPOUND_SEP.split(text) if p.strip()]
        return [self.parse(p) for p in pieces]

    def explain(self, raw_text: str) -> str:
        """一行说明：解析结论 + 不可执行时的原因与补全建议。"""
        cmd = self.parse(raw_text)
        line = cmd.explain()
        if not cmd.valid and cmd.suggestions:
            line += "；补全建议：" + "、".join(cmd.suggestions[:5])
        return line


# ============================================================ 5. 贪心调度器


@dataclass
class ExecutionContext:
    """执行上下文：为「不可执行原因解释」补充资源 / 前置条件约束。

    enforce_resources=False（默认）时只检查指令本身是否可解析；
    置 True 后演示「指令合法但条件不满足」这一类更贴近真实游戏的拒绝原因。
    """

    inventory: Set[str] = field(default_factory=set)              # 玩家背包中的物品
    locked_targets: Dict[str, str] = field(default_factory=dict)  # 目标 -> 所需道具
    enforce_resources: bool = False

    def check(self, cmd: Command) -> Optional[str]:
        """返回不可执行原因；返回 None 表示该指令可以执行。"""
        if not cmd.valid:
            return cmd.message or f"指令「{cmd.raw_text}」未识别（{cmd.reason}）"
        if not self.enforce_resources:
            return None
        if cmd.action == "use_item" and cmd.target and cmd.target not in self.inventory:
            return f"背包中没有「{cmd.target}」，无法使用（缺少道具）"
        need = self.locked_targets.get(cmd.target)
        if need and need not in self.inventory:
            return f"「{cmd.target}」处于锁定状态，需要「{need}」，当前未持有"
        return None


@dataclass
class ScheduleReport:
    """贪心调度结果：执行序列 + 被拒绝指令及原因。"""

    executed: List[Command] = field(default_factory=list)
    rejected: List[Tuple[Command, str]] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.executed) + len(self.rejected)


class GreedyScheduler:
    """贪心多指令调度器：每步选取当前优先级最高的可执行指令。

    - schedule()            : 课程原始接口，签名与行为保持不变（自测第 6 项依赖）。
    - schedule_with_report(): 验收增强接口，额外输出「不可执行原因解释」。
    - schedule_text()       : 直接对一整句复合指令完成「解析 + 调度 + 解释」。

    复杂度：有效性检查 O(M)，排序 O(M log M)，M 为子指令条数。
    """

    @staticmethod
    def schedule(commands: List[Command]) -> List[Command]:
        """按优先级从高到低返回可执行指令（原有行为，过滤掉无效指令）。"""
        valid_cmds = [c for c in commands if c.valid]
        return sorted(valid_cmds, key=lambda c: c.priority, reverse=True)

    @staticmethod
    def schedule_with_report(
        commands: List[Command],
        context: Optional[ExecutionContext] = None,
    ) -> ScheduleReport:
        """贪心调度 + 逐条给出不可执行原因。"""
        ctx = context or ExecutionContext()
        report = ScheduleReport()
        for cmd in commands:
            why = ctx.check(cmd)
            if why:
                report.rejected.append((cmd, why))
            else:
                report.executed.append(cmd)
        # sorted 是稳定排序：同优先级保持玩家输入的原始次序
        report.executed.sort(key=lambda c: c.priority, reverse=True)
        return report

    @staticmethod
    def schedule_text(
        text: str,
        parser: CommandParser,
        context: Optional[ExecutionContext] = None,
    ) -> ScheduleReport:
        """一步到位：复合指令文本 -> 调度报告。"""
        return GreedyScheduler.schedule_with_report(parser.parse_compound(text), context)

    @staticmethod
    def format_report(report: ScheduleReport) -> str:
        """把调度报告格式化为可直接粘贴进实验记录 / 展示的文本。"""
        lines = [
            f"贪心调度报告：共 {report.total} 条子指令 → 执行 {len(report.executed)} 条 / 跳过 {len(report.rejected)} 条",
            "-" * 68,
            "① 执行序列（贪心策略：每步取当前优先级最高的可执行指令）",
        ]
        if report.executed:
            for i, c in enumerate(report.executed, 1):
                lines.append(
                    f"   {i}. [P{c.priority:<2d}] {c.raw_text:<18s} -> "
                    f"{c.action}(target='{c.target or '-'}')"
                )
        else:
            lines.append("   （无可执行指令）")
        lines.append("② 不可执行原因解释")
        if report.rejected:
            for c, why in report.rejected:
                lines.append(f"   × 「{c.raw_text or '(空输入)'}」 -> {why}")
        else:
            lines.append("   （全部指令均可执行）")
        return "\n".join(lines)


# ============================================================ 6. 默认配置


# 24 条指令模板（远超任务书「不少于 10 条」的要求），中英文各一套。
DEFAULT_TEMPLATES: List[Tuple[str, str, int]] = [
    ("使用", "use_item", 10), ("use", "use_item", 10),
    ("喝下", "use_item", 10), ("服用", "use_item", 10),
    ("装备", "equip", 9), ("equip", "equip", 9),
    ("防御", "defend", 9), ("defend", "defend", 9),
    ("捡起", "pickup", 7), ("拾取", "pickup", 7), ("pickup", "pickup", 7),
    ("打开", "open", 6), ("open", "open", 6),
    ("施放", "cast", 6), ("cast", "cast", 6),
    ("攻击", "attack", 5), ("打击", "attack", 5), ("attack", "attack", 5),
    ("查看", "inspect", 4), ("look", "inspect", 4),
    ("移动", "move", 3), ("go", "move", 3),
    ("丢弃", "drop", 2), ("drop", "drop", 2),
]

# 38 条词表（用于 Trie 自动补全）。注意：「打」开头保持 4 条、「use」开头保持
# 3 条，以确保自测第 3/4 项的 Top-5 断言始终稳定通过。
DEFAULT_VOCAB: List[str] = [
    "打开宝箱", "打开木门", "打开铁门", "打击怪物",
    "使用红色药水", "使用蓝色药水", "使用铜钥匙",
    "攻击史莱姆", "攻击骷髅兵", "捡起金币", "捡起钥匙",
    "use red potion", "use blue potion", "use key",
    "open chest", "open door", "attack slime", "go north",
    # --- 扩展部分：支撑 20+ 条中英文测试指令集 ---
    "装备铁剑", "装备皮甲", "防御哥布林", "查看地图", "查看宝箱",
    "拾取铜钥匙", "移动北门", "丢弃破布", "施放火球术", "服用解毒剂",
    "open gate", "open window", "look map", "equip sword", "cast fireball",
    "drop rag", "attack goblin", "go south", "pickup coin", "defend goblin",
]


def build_default_parser() -> CommandParser:
    """构造课堂 / 验收默认使用的解析器（24 条模板 + 38 条词表）。"""
    reg = CommandRegistry()
    for kw, act, prio in DEFAULT_TEMPLATES:
        reg.register(kw, act, prio)

    trie = Trie()
    for w in DEFAULT_VOCAB:
        trie.insert(w)
    return CommandParser(reg, trie)
