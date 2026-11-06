"""第15课练习：让怪物做出选择。

你的任务（30分钟）：只完成下面标着 TODO 的三个函数
    1. is_hp_low          血量是不是很低？          （判断，只读）
    2. is_hero_in_sight   勇者是不是在范围内？      （判断，只读）
    3. attack             攻击一次，并进入冷却      （行动，会改血量和冷却）

flee、patrol、build_monster_tree、simulate 已经写好，不用改。
三个函数写完后，运行  python demo.py  就能看到怪物做出选择。

world 就是一个字典，保存游戏里的各种数据，例如：
    monster_hp / monster_max_hp   怪物当前血量 / 满血
    hero_pos / monster_pos        勇者和怪物的位置 (x, y)
    sight_range                   范围
    hero_hp                       勇者血量
    attack_cooldown               还要再等几次才能再次造成伤害
    damage / cooldown             一次伤害 / 攻击后的冷却次数
"""
from __future__ import annotations

from tree_engine import Action, BehaviorStatus, Condition, Selector, Sequence, World


# ---------------------------------------------------------------------------
# 你要完成的三个函数
# ---------------------------------------------------------------------------
def is_hp_low(world: World) -> bool:
    """怪物血量比例是否低于阈值？只读，不要修改 world。"""
    # TODO 1：先算出血量比例，再和阈值比较
    monster_max_hp = world.get("monster_max_hp", 0)
    
    # 满血为 0 时无法相除，直接当作低血
    if monster_max_hp == 0:
        return True
        
    current_hp = world.get("monster_hp", 0)
    threshold = world.get("hp_threshold", 0.3)
    ratio = current_hp / monster_max_hp
    
    # 刚好等于阈值，不算“低于”，所以必须严格小于
    return ratio < threshold


def is_hero_in_sight(world: World) -> bool:
    """勇者是否在范围内？只读，不要修改 world。"""
    # TODO 2：算出横向距离 + 纵向距离，再和 sight_range 比较
    hx, hy = world["hero_pos"]
    mx, my = world["monster_pos"]
    sight_range = world.get("sight_range", 5)
    
    # 计算曼哈顿距离（横向距离 + 纵向距离）
    distance = abs(mx - hx) + abs(my - hy)
    
    # 距离 <= sight_range 就算在范围内
    return distance <= sight_range


def attack(world: World) -> BehaviorStatus:
    """攻击一次。"""
    # TODO 3：先看冷却；冷却中就减 1 并返回运行中；否则扣勇者血量并重新进入冷却
    attack_cooldown = world.get("attack_cooldown", 0)
    
    # 还在冷却，把它减 1，不造成伤害，返回“运行中”
    if attack_cooldown > 0:
        world["attack_cooldown"] = attack_cooldown - 1
        return BehaviorStatus.RUNNING
        
    # 冷却结束，开始攻击
    damage = world.get("damage", 5)
    cooldown = world.get("cooldown", 2)
    
    # 勇者血量减去伤害（确保血量最低为0）
    new_hero_hp = max(0, world["hero_hp"] - damage)
    world["hero_hp"] = new_hero_hp
    
    # 把 attack_cooldown 设为 cooldown
    world["attack_cooldown"] = cooldown
    
    return BehaviorStatus.SUCCESS

# ---------------------------------------------------------------------------
# 下面是已经写好的部分
# ---------------------------------------------------------------------------
def _clamp(value: int, low: int, high: int) -> int:
    """把数字限制在 low 到 high 之间。"""
    return max(low, min(high, value))


def flee(world: World) -> BehaviorStatus:
    """（已提供）向远离勇者的方向走一步，不走出地图。"""
    hx, hy = (int(v) for v in world["hero_pos"])
    mx, my = (int(v) for v in world["monster_pos"])
    width, height = (int(v) for v in world.get("grid", (10, 10)))
    dx, dy = mx - hx, my - hy
    step_x = (dx > 0) - (dx < 0)
    step_y = (dy > 0) - (dy < 0)
    if step_x == 0 and step_y == 0:
        nx = mx + 1 if mx + 1 < width else mx - 1
        ny = my
    elif abs(dx) >= abs(dy):
        nx, ny = mx + step_x, my
    else:
        nx, ny = mx, my + step_y
    world["monster_pos"] = (_clamp(nx, 0, width - 1), _clamp(ny, 0, height - 1))
    return BehaviorStatus.SUCCESS


def patrol(world: World) -> BehaviorStatus:
    """（已提供）按 右、下、左、上 的顺序，走到第一个不出地图的相邻格子。"""
    mx, my = (int(v) for v in world["monster_pos"])
    width, height = (int(v) for v in world.get("grid", (10, 10)))
    for nx, ny in ((mx + 1, my), (mx, my + 1), (mx - 1, my), (mx, my - 1)):
        if 0 <= nx < width and 0 <= ny < height:
            world["monster_pos"] = (nx, ny)
            break
    return BehaviorStatus.SUCCESS


def build_monster_tree() -> Selector:
    """（已提供）搭出怪物的树：先保命，再战斗，最后巡逻。"""
    return Selector(
        "root",
        [
            Sequence("flee_seq", [Condition("is_hp_low", is_hp_low), Action("flee", flee)]),
            Sequence(
                "fight_seq",
                [Condition("is_hero_in_sight", is_hero_in_sight), Action("attack", attack)],
            ),
            Action("patrol", patrol),
        ],
    )


HERO_STEPS_PER_TICK = 2   # 勇者每一步向怪物靠近两格


def simulate(steps: int = 20, seed: int = 42) -> list[str]:
    """（已提供）勇者每步靠近怪物，让怪物的树检查一次，返回每步做的事。"""
    _ = seed
    world: World = {
        "hero_pos": (0, 0),
        "monster_pos": (9, 0),
        "monster_hp": 20,
        "monster_max_hp": 20,
        "hero_hp": 100,
        "sight_range": 5,
        "attack_cooldown": 0,
        "hp_threshold": 0.3,
        "damage": 5,
        "cooldown": 2,
        "grid": (10, 10),
    }
    tree = build_monster_tree()
    actions: list[str] = []
    for step in range(steps):
        for _ in range(HERO_STEPS_PER_TICK):
            hx, hy = world["hero_pos"]
            mx, my = world["monster_pos"]
            if hx != mx:
                hx += 1 if mx > hx else -1
            elif hy != my:
                hy += 1 if my > hy else -1
            world["hero_pos"] = (hx, hy)
        if step == max(1, steps // 2):
            world["monster_hp"] = 2          # 战斗中途，怪物受了重伤
        world["trace"] = []
        tree.tick(world)
        actions.append(str(world["last_action"]))
    return actions
# ---------------------------------------------------------------------------
# 自定义测试
# ---------------------------------------------------------------------------
def test_cooldown_no_damage():
    """测试：攻击冷却期间不造成伤害，且冷却逐回合递减。

    检查逻辑：
      - 初始 attack_cooldown = 2
      - 第1次调用 attack：冷却中，cooldown 变为 1，hero_hp 不变
      - 第2次调用 attack：冷却中，cooldown 变为 0，hero_hp 不变
      - 第3次调用 attack：冷却结束，造成伤害，cooldown 重新设为 2
    """
    from enum import Enum

    class BehaviorStatus(Enum):
        SUCCESS = "success"
        RUNNING = "running"

    # 模拟 world 字典
    world = {
        "hero_hp": 100,
        "attack_cooldown": 2,
        "damage": 5,
        "cooldown": 2,
    }

    # 第1次攻击：应该在冷却中
    result = attack(world)
    assert result == BehaviorStatus.RUNNING, f"期望 RUNNING，实际 {result}"
    assert world["hero_hp"] == 100, f"血量应未变，实际 {world['hero_hp']}"
    assert world["attack_cooldown"] == 1, f"冷却应减为1，实际 {world['attack_cooldown']}"
    print("  第1次攻击（冷却中）：通过")

    # 第2次攻击：仍在冷却中
    result = attack(world)
    assert result == BehaviorStatus.RUNNING, f"期望 RUNNING，实际 {result}"
    assert world["hero_hp"] == 100, f"血量应未变，实际 {world['hero_hp']}"
    assert world["attack_cooldown"] == 0, f"冷却应减为0，实际 {world['attack_cooldown']}"
    print("  第2次攻击（冷却中）：通过")

    # 第3次攻击：冷却结束，可以攻击
    result = attack(world)
    assert result == BehaviorStatus.SUCCESS, f"期望 SUCCESS，实际 {result}"
    assert world["hero_hp"] == 95, f"血量应扣5，实际 {world['hero_hp']}"
    assert world["attack_cooldown"] == 2, f"冷却应重置为2，实际 {world['attack_cooldown']}"
    print("  第3次攻击（冷却结束）：通过")

    print("\n【自定义测试】冷却期间不造成伤害：全部通过")


# 运行测试
if __name__ == "__main__":
    test_cooldown_no_damage()
