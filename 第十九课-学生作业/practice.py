from collections import deque
from support import RunSupport

def bfs_path(graph, start, goal, recorder=None):
    # 保留函数名、参数和返回格式；已删除开头的提示raise。
    run = RunSupport('bfs', recorder, start, goal)
    # 端点不可通行（起点或目标是墙/越界）时，直接判定 blocked 失败。
    if not graph.passable(start) or not graph.passable(goal):
        return run.failure(blocked=True)

    # 1) 初始化：起点入队、标记已发现、来源表为空。
    frontier = deque([start])
    seen = {start}
    came_from = {}

    # 2) 核心循环：BFS 从队首取出节点，保证按到起点的步数逐层扩展，
    #    因此第一次取出 goal 时即为最短路径。
    while frontier:
        current = frontier.popleft()
        run.expand(current, len(frontier))
        if current == goal:
            return run.success(came_from, start, goal)
        # graph.neighbors 只返回界内且可通行的邻居（北、东、南、西）。
        for nxt in graph.neighbors(current):
            if nxt in seen:
                continue
            seen.add(nxt)
            came_from[nxt] = current
            frontier.append(nxt)
            run.enqueue(nxt, current, len(frontier))

    # 3) 队列耗尽仍未到达 goal：不可达，返回普通失败。
    return run.failure()
