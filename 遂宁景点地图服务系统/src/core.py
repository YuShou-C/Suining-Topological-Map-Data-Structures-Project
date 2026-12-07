"""邻接表、简单路径、链地址哈希与最短路。仅使用标准库。"""
from dataclasses import dataclass
from heapq import heappush, heappop
from itertools import product

MODES = {"步行": (5.0, 0.0), "公交车": (25.0, 0.8), "自驾": (45.0, 1.6)}  # km/h, 元/km


@dataclass(frozen=True)
class Route:
    nodes: tuple[int, ...]
    modes: tuple[str, ...]
    distance: float
    minutes: float
    cost: float


class PathHash:
    """起点固定；终点编号取模；桶内链表按指定顺序排列。"""
    class Node:
        def __init__(self, end, path, next_node=None):
            self.end, self.path, self.next = end, path, next_node

    def __init__(self, size):
        self.buckets = [None] * max(1, size)

    @staticmethod
    def key(p):
        return (p.nodes[-1], len(p.nodes) - 2, p.minutes, p.cost, p.distance)

    def insert(self, path):
        end = path.nodes[-1]
        i = end % len(self.buckets)
        node = self.Node(end, path)
        head = self.buckets[i]
        if head is None or self.key(path) < self.key(head.path):
            node.next, self.buckets[i] = head, node
            return
        while head.next and self.key(head.next.path) <= self.key(path):
            head = head.next
        node.next, head.next = head.next, node

    def search(self, end):
        node = self.buckets[end % len(self.buckets)]
        while node:
            if node.end == end:
                yield node.path
            node = node.next

    def load(self, paths):
        """批量建表：先排序，再线性连接链表，避免逐条有序插入的平方开销。"""
        tails = [None] * len(self.buckets)
        for path in sorted(paths, key=self.key):
            end = path.nodes[-1]
            i = end % len(self.buckets)
            node = self.Node(end, path)
            if tails[i] is None:
                self.buckets[i] = node
            else:
                tails[i].next = node
            tails[i] = node


class Graph:
    def __init__(self):
        self.spots = {}  # id -> (name, x, y)
        self.adj = {}    # id -> {neighbor: km}

    def add_spot(self, ident, name, x, y):
        if ident in self.spots or not name.strip():
            raise ValueError("景点编号重复或名称为空")
        self.spots[ident] = (name.strip(), float(x), float(y))
        self.adj[ident] = {}

    def add_edge(self, a, b, km):
        if a not in self.spots or b not in self.spots or a == b or km <= 0:
            raise ValueError("请检查景点编号与正数距离")
        self.adj[a][b] = self.adj[b][a] = float(km)

    def paths(self, start, end):
        """DFS 只枚举不重复景点的拓扑路线。"""
        def visit(u, seen, path):
            if u == end:
                yield tuple(path)
                return
            for v in sorted(self.adj[u]):
                if v not in seen:
                    seen.add(v); path.append(v)
                    yield from visit(v, seen, path)
                    path.pop(); seen.remove(v)
        yield from visit(start, {start}, [start])

    def route(self, nodes, modes):
        distances = [self.adj[a][b] for a, b in zip(nodes, nodes[1:])]
        return Route(tuple(nodes), tuple(modes), sum(distances),
                     sum(km / MODES[m][0] * 60 for km, m in zip(distances, modes)),
                     sum(km * MODES[m][1] for km, m in zip(distances, modes)))

    def variants(self, nodes):
        for modes in product(MODES, repeat=len(nodes) - 1):
            yield self.route(nodes, modes)

    def shortest(self, start, metric):
        """堆优化 Dijkstra；同权时优先少换乘/少经过景点。"""
        best = {start: (0.0, 0)}
        prev = {}
        heap = [(0.0, 0, start)]
        while heap:
            value, hops, u = heappop(heap)
            if (value, hops) != best[u]:
                continue
            for v, km in self.adj[u].items():
                for mode, (speed, price) in MODES.items():
                    weight = {"距离": km, "时间": km / speed * 60, "费用": km * price}[metric]
                    candidate = (round(value + weight, 9), hops + 1)
                    if candidate < best.get(v, (float("inf"), float("inf"))):
                        best[v] = candidate; prev[v] = (u, mode)
                        heappush(heap, (*candidate, v))
        result = {}
        for target in best:
            if target == start: continue
            nodes, modes, u = [target], [], target
            while u != start:
                u, mode = prev[u]
                nodes.append(u); modes.append(mode)
            result[target] = self.route(tuple(reversed(nodes)), tuple(reversed(modes)))
        return result
