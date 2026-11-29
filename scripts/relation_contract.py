"""Validate the declared relationship before searching for a visual family."""
from collections import defaultdict

FAMILIES = {'comparison': 'F15', 'hierarchy': 'F14', 'sequence': 'F13',
            'feedback': 'F07', 'handoff': 'F16'}


def validate(spec):
    kind = spec.get('kind')
    if kind not in FAMILIES:
        raise ValueError('支持 comparison、hierarchy、sequence、feedback、handoff；请先确定关系。')
    raw = spec.get('nodes', [])
    nodes = {row['id']: row for row in raw}
    if len(nodes) < 2 or len(nodes) != len(raw) or any(not key or not row.get('label') for key, row in nodes.items()):
        raise ValueError('节点至少两个，需有独立 ID 和可阅读名称。')
    if kind == 'comparison':
        if len(nodes) != 2:
            raise ValueError('二元比较恰需两组；三组及以上改用多列矩阵。')
        dims = spec.get('dimensions', [])
        if not dims or len(set(dims)) != len(dims) or any(not d for d in dims):
            raise ValueError('请列出双方都采用的比较维度。')
        if any(set(row.get('values', {})) != set(dims) for row in raw):
            raise ValueError('双方的比较维度应一致；资料未提供的字段请填 null。')
        return FAMILIES[kind]

    links = spec.get('edges', [])
    outgoing, incoming = defaultdict(list), defaultdict(list)
    for edge in links:
        a, b = edge['from'], edge['to']
        if a not in nodes or b not in nodes or a == b or not edge.get('meaning'):
            raise ValueError(f'{a} → {b} 缺少有效的起点、终点或关系说明。')
        if edge.get('type', 'forward') not in ('forward', 'feedback'):
            raise ValueError('未知连接类型。')
        if edge.get('type') == 'feedback':
            if kind != 'feedback':
                raise ValueError('反馈连线需使用反馈结构。')
            continue
        if b in outgoing[a]:
            raise ValueError(f'重复连接 {a} → {b}。')
        outgoing[a].append(b)
        incoming[b].append(a)
    if not links:
        raise ValueError('需说明节点之间的连接。')

    def reachable(start):
        visited, pending = set(), list(outgoing[start])
        while pending:
            key = pending.pop()
            if key not in visited:
                visited.add(key)
                pending.extend(outgoing[key])
        return visited

    if any(key in reachable(key) for key in nodes):
        raise ValueError('正向连接成环；层级或先后关系应拆环，回边单独声明为反馈。')
    if kind == 'hierarchy':
        roots = [key for key in nodes if not incoming[key]]
        if len(roots) != 1 or any(len(parents) > 1 for parents in incoming.values()):
            raise ValueError('树状层级需要一个根节点；多重归属请另建网络关系。')
    else:
        order = spec.get('order', [])
        if len(order) != len(nodes) or set(order) != set(nodes):
            raise ValueError('请列出所有节点的先后顺序。')
        if any(order.index(a) >= order.index(b) for a, targets in outgoing.items() for b in targets):
            raise ValueError('流程方向与声明顺序矛盾，请检查连线两端。')
        if any(not incoming[key] and not outgoing[key] for key in nodes):
            raise ValueError('存在孤立节点，请补充连接或另行分组。')
        if kind == 'handoff':
            roles = [n.get('owner') for n in raw]
            if not all(roles) or len(set(roles)) < 2:
                raise ValueError('交接至少需要两方有名称的责任主体。')
            if not any(nodes[a]['owner'] != nodes[b]['owner'] for a in nodes for b in outgoing[a]):
                raise ValueError('没有跨责任主体的交接。')
        if kind == 'feedback':
            returns = [e for e in links if e.get('type') == 'feedback']
            if not returns:
                raise ValueError('反馈结构缺少回边；线性顺序请用时序结构。')
            for e in returns:
                a, b = e['from'], e['to']
                if a not in reachable(b):
                    raise ValueError(f'反馈方向错误：{a} → {b} 未回到前序节点。')
    return FAMILIES[kind]
