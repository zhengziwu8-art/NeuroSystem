"""
[evaluation_set.py] NL2SQL 评测集 — 自然语言 → 预期 SQL → 预期结果

功能:
  提供一组人工标注的"自然语言查询 → 预期 SQL → 预期结果"对，
  用于量化评估 NL2SQL 的准确率。每次修改 Prompt 或 Agent 逻辑后，
  运行 verify_nl2sql_accuracy.py 即可看到准确率变化。

使用方式:
  from dev_verification.evaluation_set import EVALUATION_SET
  for item in EVALUATION_SET:
      nl, expected_sql_hint, expected_result_hint, category = item

数据格式:
  each = (natural_language, sql_hint, result_hint, category)
    - natural_language:   用户输入的自然语言查询
    - sql_hint:           预期的 SQL 关键词/模式（用于模糊匹配验证）
    - result_hint:        预期结果的关键词/数值（用于执行结果验证）
    - category:           查询类别（方便分层统计）

注意事项:
  - sql_hint 使用的是"关键词匹配"而非"全文匹配"，因为 LLM 生成的 SQL
    在写法上可以有多种变体（如别名、大小写、括号风格），但核心关键词应一致。
  - result_hint 使用的是"预期结果包含字符串"的匹配方式。
  - 你可以根据自己的需求增删改这个集合，每次修改后重新运行评测即可。
"""

# 每条记录: (自然语言, SQL关键词, 预期结果关键词, 类别)
EVALUATION_SET = [
    # ────────── 计数类 ──────────
    (
        "connection 表有多少条记录？",
        "SELECT COUNT(*) FROM connection",
        "1048575",
        "count",
    ),
    (
        "neurons 表有多少条记录？",
        "SELECT COUNT(*) FROM neurons",
        "139255",
        "count",
    ),
    (
        "names 表有多少条记录？",
        "SELECT COUNT(*) FROM names",
        "139255",
        "count",
    ),

    # ────────── DISTINCT / 枚举类 ──────────
    (
        "有哪些不同的 neuropil 区域？",
        "SELECT DISTINCT neuropil FROM connection",
        "neuropil",
        "enum",
    ),
    (
        "神经递质有哪些类型？",
        "SELECT DISTINCT nt_type FROM neurons",
        "nt_type",
        "enum",
    ),
    (
        "有哪些不同的 group 分类？",
        "SELECT DISTINCT group FROM names",
        "group",
        "enum",
    ),

    # ────────── 条件筛选类 ──────────
    (
        "找出发射 GABA 的神经元",
        "SELECT DISTINCT n.root_id FROM neurons n WHERE n.nt_type = 'GABA'",
        "root_id",
        "filter",
    ),
    (
        "找出发射 ACH 的神经元",
        "SELECT DISTINCT n.root_id FROM neurons n WHERE n.nt_type = 'ACH'",
        "root_id",
        "filter",
    ),
    (
        "ME 脑区有多少个神经元？",
        "SELECT COUNT(DISTINCT n.root_id) FROM names n WHERE n.group LIKE 'ME%'",
        "66769",
        "filter",
    ),
    (
        "LA 脑区有多少个神经元？",
        "SELECT COUNT(DISTINCT n.root_id) FROM names n WHERE n.group LIKE 'LA%'",
        "6446",
        "filter",
    ),

    # ────────── JOIN 多表查询类 ──────────
    (
        "AL 脑区到 MB 脑区的连接",
        "SELECT c.* FROM connection c JOIN names n1 ON c.pre_root_id = n1.root_id JOIN names n2 ON c.post_root_id = n2.root_id WHERE n1.group LIKE 'AL%' AND n2.group LIKE 'MB%'",
        "pre_root_id",
        "join",
    ),
    (
        "GABA 神经元的下游连接",
        "SELECT c.* FROM connection c JOIN neurons n ON c.pre_root_id = n.root_id WHERE n.nt_type = 'GABA'",
        "pre_root_id",
        "join",
    ),
    (
        "ME 脑区中发射 GABA 的神经元",
        "SELECT DISTINCT n.root_id FROM neurons n JOIN names nm ON n.root_id = nm.root_id WHERE n.nt_type = 'GABA' AND nm.group LIKE 'ME%'",
        "root_id",
        "join",
    ),

    # ────────── 聚合排序类 ──────────
    (
        "连接数最多的前 5 个突触前神经元",
        "SELECT c.pre_root_id, SUM(c.syn_count) FROM connection c GROUP BY c.pre_root_id ORDER BY SUM(c.syn_count) DESC LIMIT 5",
        "pre_root_id",
        "aggregate",
    ),
    (
        "每个 neuropil 区域的连接数",
        "SELECT neuropil, COUNT(*) FROM connection GROUP BY neuropil ORDER BY COUNT(*) DESC",
        "neuropil",
        "aggregate",
    ),
    (
        "哪个脑区的神经元数量最多？",
        "SELECT n.group, COUNT(DISTINCT n.root_id) FROM names n GROUP BY n.group ORDER BY COUNT(DISTINCT n.root_id) DESC LIMIT 1",
        "ME",
        "aggregate",
    ),

    # ────────── 边缘情况 ──────────
    (
        "",
        "-- NO_SQL",
        "-- NO_SQL",
        "edge",
    ),
    (
        "你好，今天天气怎么样？",
        "-- NO_SQL",
        "-- NO_SQL",
        "edge",
    ),
]

# 类别列表（用于分层统计）
CATEGORIES = ["count", "enum", "filter", "join", "aggregate", "edge"]


def get_queries_by_category(category: str) -> list:
    """按类别筛选评测集条目"""
    return [item for item in EVALUATION_SET if item[3] == category]


def summary() -> str:
    """返回评测集的统计摘要"""
    lines = [f"NL2SQL 评测集统计"]
    lines.append(f"{'='*40}")
    lines.append(f"  总条目: {len(EVALUATION_SET)}")
    for cat in CATEGORIES:
        items = get_queries_by_category(cat)
        lines.append(f"  {cat}: {len(items)} 条")
    lines.append(f"{'='*40}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(summary())
    print()
    for i, (nl, sql_hint, result_hint, cat) in enumerate(EVALUATION_SET, 1):
        print(f"{i:2d}. [{cat:10s}] {nl[:50]}")
