#!/usr/bin/env python3
"""Retrieve original atlas cases by keyword and verified relationship."""
import argparse,json,re
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'references'/'visual-atlas'
GROUP_NAMES = {"B01": "foundations", "B02": "workflows"}
ALIASES={
'F01':'分层 底座 能力体系 堆叠 支撑', 'F02':'生态 平台 辐射 中心 环绕 多方', 'F03':'双目标 协同 双翼 平衡 降本增效', 'F04':'并列 同级 分类 观点 能力 角色边界', 'F05':'指标 证据 KPI 支撑 结论', 'F06':'治理 标准 机制 工具 质量 PDCA', 'F07':'闭环 飞轮 循环 反馈 复盘 双循环', 'F08':'漏斗 转化 获客 AARRR', 'F09':'收敛 发散 沙漏 双钻 枢纽 双旅程 提炼', 'F10':'映射 转译 重分类 跨框架 场景对应', 'F11':'架构 系统 数据中台 基础设施 平台 横切 依赖 模块', 'F12':'目标 牵引 攻坚 里程碑', 'F13':'时间轴 路线图 发展历程 里程碑 线性 顺序 蛇形 折返 推进', 'F14':'树 树状 组织架构 父子 分解 层级 分类', 'F15':'矩阵 表格 多维 对照 比较 交叉 行列', 'F16':'跨部门 交接 泳道 多角色 协作 分工 责任', 'F17':'决策 条件 分支 判断 返工 审核 例外 分流', 'F18':'客户旅程 用户旅程 服务蓝图 触点 情绪 体验 客户路径', 'F19':'诊断 策略 问题 措施 成果 行动 目标 验收 映射', 'F20':'交易 信息流 资金流 对象流转 多方 回传 供给 权限 请求', 'F21':'共同作用 三要素 交集 约束 三角 共识', 'F22':'数据图表 柱图 饼图 百分比 指标 数据对比 统计 量化'}
ALIASES["F15"] += " 区别 对比 优缺点 象限 优先级 交叉维度 compare versus"
ALIASES["F19"] += " 对应关系 对策 诊断发现 处置 措施"


def _routes(query, family):
    """Match relationship clues without constructing edges."""
    compact = re.sub(r"[\s,，、;/→⇒\-—>]+", "", query.casefold())
    # An explicit comparison asks a different question of the same subjects.
    if any(word in compact for word in ("比较", "对比", "区别", "优缺点", "compare", "versus")):
        return []
    routes = json.loads((P / "retrieval-routes.json").read_text(encoding="utf-8"))
    selected = []
    for rule in routes:
        if family and family != rule["family"]:
            continue
        clues = next((group for group in rule["match_any_sets"]
                      if all(re.sub(r"[\s-]+", "", word.casefold()) in compact for word in group)), None)
        if clues:
            selected.append({"family": rule["family"], "matched": clues, "prefer": rule["prefer"],
                             "use": rule["use"], "verify": rule["verify"]})
    # An explicit return path refines the short "查补追" process; preserve genuine mixed intents.
    if any(rule["family"] == "F07" for rule in selected):
        sequence_only = {rule["prefer"] for rule in routes if rule.get("refined_by_feedback")}
        selected = [rule for rule in selected if rule["prefer"] not in sequence_only]
    return selected


def _term_score(term, title, full_text, aliases):
    if len(term) == 1:
        return 2 if term in aliases or term == title else 0
    return (4 * (term in title) + 2 * (term in full_text)
            + 2 * any(alias == term or (len(alias) > 1 and alias in term) for alias in aliases))


def search(query="", family=None, batch=None, limit=8, grouped=False):
    """Return original cases and explain the clues for the proposed form."""
    terms = [word.casefold() for word in re.split(r"[\s,，、;/]+", query.strip()) if word]
    routes = _routes(query, family) if terms else []
    by_family = {rule["family"] for rule in routes}
    preferred = {rule["prefer"] for rule in routes}
    # A checked, multi-clue form ranks ahead of incidental substrings in catalog prose.
    route_weight = 8 * len(terms) + 1
    group = GROUP_NAMES.get(batch, batch)
    families = {entry["id"]: entry for entry in
                json.loads((P / "family-registry.json").read_text(encoding="utf-8"))["families"]}
    hits = []
    for file in sorted(P.glob("*-catalog.json")):
        catalog = json.loads(file.read_text(encoding="utf-8"))
        if catalog["schema"] != 2:
            raise ValueError(f"Unsupported atlas catalog schema: {file.name}")
        for entry in catalog["entries"]:
            family_id = entry["family"]
            family_row = families[family_id]
            if (family and family != family_id) or (group and group != family_row["group"]):
                continue
            fields = ("name", "relation", "observed_structure", "review_rule", "page_specific_risk")
            prose = " ".join(str(entry.get(field, "")) for field in fields).casefold()
            aliases = ALIASES.get(family_id, "").casefold().split()
            title = entry["name"].casefold()
            score = sum(_term_score(word, title, prose, aliases) for word in terms)
            if family_id in by_family:
                score += route_weight
                if entry["id"] in preferred:
                    score += route_weight
            if terms and not score:
                continue
            hits.append((score, entry["id"], entry, family_row))
    hits.sort(key=lambda hit: (-hit[0], hit[1]))
    result, seen = [], set()
    for score, _, entry, fam in hits:
        if grouped:
            key = entry["family"]
            if key in seen:
                continue
            seen.add(key)
            result.append({"family": key, "family_name": fam["name"], "candidate": entry,
                           "matched_samples": [e["id"] for _, _, e, _ in hits if e["family"] == key][:8],
                           "match_score": score})
        else:
            result.append(entry)
    families_in_hits = {entry["family"] for _, _, entry, _ in hits}
    active = [rule for rule in routes if rule["family"] in families_in_hits]
    if not hits:
        status = "no_candidates"
        action = "先写清实体、每条边的起点、终点和载荷，用已知关系词再查。仍无对应样本时按来源原生重绘，登记未覆盖的结构。"
    elif len({rule["family"] for rule in active}) > 1:
        status = "multiple_relations"
        action = "查询同时涉及不同关系。先核对本页要回答的问题，必要时拆成主图与局部图。"
    elif active:
        status = "structural_reference"
        action = "按匹配到的结构审阅原材料，再决定采用原型、组合或原生重绘。"
    else:
        status = "keyword_candidates" if terms else "catalog"
        action = "核对样本的实际关系与绘制范围，确认后再选用。"
    return {"status": status, "routes": active, "next_step": action, "candidates": result[:max(0, limit)]}


def run(query="", family=None, batch=None, limit=8, grouped=False):
    """Compatibility API for callers expecting an array of catalog records."""
    return search(query, family, batch, limit, grouped)["candidates"]
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', default='')
    parser.add_argument('--family')
    parser.add_argument('--batch', choices=[*GROUP_NAMES.values(), *GROUP_NAMES],
                        help='Limit to foundations or workflows; accepts older group-option names')
    parser.add_argument('--limit', type=int, default=8)
    parser.add_argument('--grouped', action='store_true')
    parser.add_argument('--explain', action='store_true', help='Include matched relationship clues, limits of the reference and the next step')
    parser.add_argument('--relation', type=Path, help='Validate a structured comparison, tree, sequence, loop, or handoff before selecting the family')
    args = parser.parse_args()
    family = args.family
    if args.relation:
        from relation_contract import validate
        try:
            selected = validate(json.loads(args.relation.read_text(encoding='utf-8-sig')))
        except (KeyError, TypeError, ValueError) as error:
            parser.error(str(error))
        if family and family != selected:
            parser.error(f'Proposed family {family} conflicts with the checked relation {selected}')
        family = selected
    result = search(args.query, family, args.batch, args.limit, args.grouped)
    if args.relation and result["status"] == "no_candidates":
        # A validated topology is stronger than a miss on the supplied business vocabulary.
        result = search("", family, args.batch, args.limit, args.grouped)
        if result["status"] == "catalog":
            result["status"] = "validated_family"
            result["next_step"] = "业务词未命中，按已验证的关系族列出结构参照。逐条对照来源中的节点与连接。"
    print(json.dumps(result if args.explain else result["candidates"], ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
