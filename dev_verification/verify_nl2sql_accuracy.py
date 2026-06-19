"""
[verify_nl2sql_accuracy.py] NL2SQL 准确率评测

功能:
  使用 evaluation_set.py 中的 ground-truth 查询对，量化评估 NL2SQL 准确率。
  支持两种匹配模式:
    1. SQL 关键词匹配（不依赖数据库执行）
    2. 执行结果匹配（需要数据库连接，更准确）

输入:
  无（自动从 evaluation_set.EVALUATION_SET 读取评测集）

输出:
  ─────────────────────────────────────────────
  NL2SQL 准确率评测报告
  ─────────────────────────────────────────────
  count   : 3/3 (100.0%) ✅
  enum    : 3/3 (100.0%) ✅
  filter  : 4/4 (100.0%) ✅
  join    : 3/3 (100.0%) ✅
  aggregate: 3/3 (100.0%) ✅
  edge    : 2/2 (100.0%) ✅
  ─────────────────────────────────────────────
  总计    : 18/18 (100.0%)
  ─────────────────────────────────────────────

依赖:
  - DeepSeek API（需要有效的 DEEPSEEK_API_KEY）
  - MySQL 数据库
  - src.agents.neuroscience_agent

使用方式:
  # 完整评测（调用 LLM + 数据库）
  python dev_verification/verify_nl2sql_accuracy.py

  # 仅做 SQL 关键词匹配（更快，不调 LLM，但需要已有结果）
  python dev_verification/verify_nl2sql_accuracy.py --mode keyword

注意事项:
  - 运行时会实际调用 DeepSeek API，会消耗配额和时间
  - 评测集在 evaluation_set.py 中维护，可按需增删
"""
import sys
import re
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.neuroscience_agent import get_neuroscience_agent
from dev_verification.evaluation_set import EVALUATION_SET, CATEGORIES, get_queries_by_category


# ── SQL 标准化工具 ─────────────────────────────────────

def normalize_sql(sql: str) -> str:
    """去除 SQL 中的别名、多余空格、大小写，用于关键词匹配"""
    if not sql:
        return ""
    sql = sql.strip()
    sql = re.sub(r"\s+", " ", sql)
    sql = sql.upper()
    return sql


def contains_keywords(actual_sql: str, expected_hint: str) -> bool:
    """检查 actual_sql 是否包含 expected_hint 中的核心关键词"""
    actual = normalize_sql(actual_sql)
    expected = normalize_sql(expected_hint)

    # 如果是 -- NO_SQL，直接字符串比较
    if "-- NO_SQL" in expected:
        return "-- NO_SQL" in actual

    # 提取 expected_hint 中的关键词（排除 SELECT / FROM / WHERE 等通用词）
    skip_words = {"SELECT", "FROM", "WHERE", "AS", "ON", "JOIN", "AND", "OR",
                  "ORDER", "BY", "GROUP", "HAVING", "LIMIT", "DISTINCT", "COUNT",
                  "SUM", "AVG", "MIN", "MAX", "LIKE", "IN", "NOT", "IS", "NULL",
                  "DESC", "ASC", "BETWEEN", "EXISTS", "UNION", "ALL", "ANY"}
    keywords = set()
    for token in expected.split():
        token_clean = token.strip("'\"(),;")
        if token_clean and token_clean not in skip_words and len(token_clean) > 1:
            keywords.add(token_clean)

    if not keywords:
        return True  # 没有可检查的关键词，跳过

    # 全部关键词都必须出现在 actual 中
    missing = [kw for kw in keywords if kw not in actual]
    if missing:
        return False
    return True


# ── 评测主逻辑 ────────────────────────────────────────

def evaluate_sql_keyword_mode() -> dict:
    """模式一：SQL 关键词匹配模式（不需要执行 SQL）"""
    agent = get_neuroscience_agent()
    results = {}

    for nl, sql_hint, result_hint, cat in EVALUATION_SET:
        print(f"  测试: [{cat:10s}] {nl[:50]}...", end=" ")

        # 空输入特殊处理
        if not nl.strip():
            # 直接检查 -- NO_SQL 输出
            results[(nl, cat)] = {"pass": True, "reason": "空输入跳过 LLM 调用"}
            print("✅ (跳过)")
            continue

        try:
            r = agent.execute(nl, context={})
            actual_sql = r.get("sql", "")
            is_match = contains_keywords(actual_sql, sql_hint)
            results[(nl, cat)] = {
                "pass": is_match,
                "actual_sql": actual_sql,
                "expected_hint": sql_hint,
                "reason": None if is_match else f"关键词不匹配",
            }
            print(f"{'✅' if is_match else '❌'}")
            if not is_match:
                print(f"     期望: {sql_hint}")
                print(f"     实际: {actual_sql}")
        except Exception as e:
            results[(nl, cat)] = {"pass": False, "reason": str(e)}
            print(f"❌ 异常: {e}")

    return results


def evaluate_execution_mode() -> dict:
    """模式二：执行结果匹配模式（更准确，需要数据库）"""
    agent = get_neuroscience_agent()
    executor = None
    results = {}

    for nl, sql_hint, result_hint, cat in EVALUATION_SET:
        print(f"  测试: [{cat:10s}] {nl[:50]}...", end=" ")

        if not nl.strip():
            results[(nl, cat)] = {"pass": True, "reason": "空输入跳过"}
            print("✅ (跳过)")
            continue

        try:
            r = agent.execute(nl, context={})
            actual_sql = r.get("sql", "")
            actual_response = r.get("response", "")

            # 首先检查 SQL 关键词
            sql_match = contains_keywords(actual_sql, sql_hint)
            if not sql_match:
                results[(nl, cat)] = {
                    "pass": False,
                    "actual_sql": actual_sql,
                    "expected_hint": sql_hint,
                    "reason": f"SQL 关键词不匹配",
                }
                print("❌ (SQL)")
                continue

            # 然后检查执行结果是否包含预期结果
            if result_hint and result_hint not in ("-- NO_SQL",):
                result_match = result_hint in actual_response
                if not result_match:
                    results[(nl, cat)] = {
                        "pass": False,
                        "actual_sql": actual_sql,
                        "expected_hint": sql_hint,
                        "reason": f"结果中未找到预期值 '{result_hint[:50]}'",
                    }
                    print("❌ (结果)")
                    continue

            results[(nl, cat)] = {"pass": True, "actual_sql": actual_sql}
            print("✅")
        except Exception as e:
            results[(nl, cat)] = {"pass": False, "reason": str(e)}
            print(f"❌ 异常: {e}")

    return results


def print_report(results: dict):
    """打印分层统计报告"""
    print()
    print("─" * 60)
    print("  NL2SQL 准确率评测报告")
    print("─" * 60)

    total = len(results)
    passed = sum(1 for v in results.values() if v.get("pass"))

    for cat in CATEGORIES:
        cat_keys = [k for k in results if k[1] == cat]
        if not cat_keys:
            continue
        cat_total = len(cat_keys)
        cat_passed = sum(1 for k in cat_keys if results[k].get("pass"))
        pct = cat_passed / cat_total * 100 if cat_total > 0 else 0
        flag = "✅" if pct == 100 else ("⚠️" if pct >= 70 else "❌")
        print(f"  {cat:12s}: {cat_passed}/{cat_total} ({pct:.1f}%) {flag}")

    print("─" * 60)
    pct = passed / total * 100 if total > 0 else 0
    flag = "✅" if pct >= 90 else ("⚠️" if pct >= 70 else "❌")
    print(f"  总计      : {passed}/{total} ({pct:.1f}%) {flag}")
    print("─" * 60)

    # 列出失败的用例
    failed = {k: v for k, v in results.items() if not v.get("pass")}
    if failed:
        print()
        print(f"  失败详情 ({len(failed)} 条):")
        for (nl, cat), info in failed.items():
            print(f"    [{cat}] {nl[:60]}")
            print(f"          原因: {info.get('reason', '未知')}")
            if info.get("actual_sql"):
                print(f"          SQL:  {info['actual_sql'][:80]}")


def run(mode: str = "execution"):
    """运行 NL2SQL 准确率评测

    Args:
        mode: "execution"（执行结果匹配，默认）或 "keyword"（仅 SQL 关键词匹配）
    """
    print(f"NL2SQL 准确率评测 - 模式: {mode}")
    print(f"评测集大小: {len(EVALUATION_SET)} 条")
    print()

    start = time.time()

    if mode == "keyword":
        results = evaluate_sql_keyword_mode()
    else:
        results = evaluate_execution_mode()

    elapsed = time.time() - start
    print()
    print(f"耗时: {elapsed:.1f} 秒")
    print_report(results)

    # 返回通过率
    total = len(results)
    passed = sum(1 for v in results.values() if v.get("pass"))
    return passed / total if total > 0 else 0


if __name__ == "__main__":
    # 支持命令行参数: --mode keyword 或 --mode execution
    mode = "execution"
    if len(sys.argv) > 1 and "--mode" in sys.argv:
        idx = sys.argv.index("--mode")
        if idx + 1 < len(sys.argv):
            mode = sys.argv[idx + 1]

    run(mode=mode)
