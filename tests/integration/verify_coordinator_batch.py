"""
[verify_coordinator_batch.py] 批量 Coordinator 集成测试

功能:
  从 sample_queries.txt（或 --file 指定的文件）读取自然语言查询，
  逐个提交给 Coordinator 处理，输出每条查询的 Agent 回答。
  **依赖真实 DeepSeek API + MySQL，属于集成测试。**

输入:
  - 默认加载 tests/sample_queries.txt
  - 或通过 --file path/to/queries.txt 指定其他文件（每行一条查询）

输出:
  对每条查询输出:
  ┌─────────────────────────────────────────────────────
  │  [#1] 查询: connection 表有多少条记录？
  │  ├─ Agent: nl2sql
  │  ├─ SQL:  SELECT COUNT(*) FROM connection
  │  └─ 回答: ... (截取前 500 字符)
  └─────────────────────────────────────────────────────
  末尾汇总统计

使用方式:
  # 默认加载 tests/sample_queries.txt
  python tests/integration/verify_coordinator_batch.py

  # 加载自定义查询文件
  python tests/integration/verify_coordinator_batch.py --file my_queries.txt

  # 只显示摘要
  python tests/integration/verify_coordinator_batch.py --brief

  # 保存结果到文件
  python tests/integration/verify_coordinator_batch.py --output results.json

  # 仅运行前 N 条
  python tests/integration/verify_coordinator_batch.py --max 3
"""
import sys
import json
import time
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.coordinator import Coordinator
from src.utils.logger import logger
import logging
logger.setLevel(logging.WARNING)  # 减少日志噪音


# ============================================================
# 核心逻辑
# ============================================================

def load_queries_from_file(filepath: str) -> list:
    """从文本文件加载查询（每行一条，跳过空行和 # 注释）"""
    queries = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    queries.append(line)
    except FileNotFoundError:
        print(f"错误: 文件不存在 — {filepath}")
        raise
    except PermissionError:
        print(f"错误: 无权限读取 — {filepath}")
        raise
    except UnicodeDecodeError:
        print(f"错误: 文件编码不是 UTF-8 — {filepath}")
        raise
    return queries


def truncate(text: str, max_len: int = 300) -> str:
    """截断长文本"""
    if not text:
        return "(空)"
    text = text.replace("\n", " ").replace("\r", " ")
    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def run_batch(
    queries: list,
    coordinator: Coordinator,
    brief: bool = False,
    output_file: str = None,
):
    """批量运行查询并输出结果"""
    results = []
    total = len(queries)
    passed = 0
    failed = 0

    print(f"\n{'='*60}")
    print(f"  批量测试 — 共 {total} 条查询")
    print(f"{'='*60}\n")

    for i, query in enumerate(queries, 1):
        # 初始化变量，防止 try 块中异常导致后续 NameError
        agent = "N/A"
        status = "error"
        response = ""
        sql = ""
        elapsed = 0.0

        print(f"[#{i}/{total}] 查询: {truncate(query, 100)}")
        print(f"{'─'*50}")

        try:
            start = time.time()
            result = coordinator.process_query(query, session_id=f"batch_{i}")
            elapsed = time.time() - start

            agent = result.get("agent_used", "N/A")
            status = result.get("status", "error")
            response = result.get("response", "")
            sql = result.get("sql", "")

            print(f"  Agent: {agent}  |  耗时: {elapsed:.1f}s  |  状态: {status}")
            if sql:
                print(f"  SQL:   {truncate(sql, 200)}")
            if not brief:
                print(f"  回答:\n{truncate(response, 500)}")
            else:
                print(f"  回答: {truncate(response, 200)}")

            if status == "success":
                passed += 1
            else:
                failed += 1

        except Exception as e:
            print(f"  ❌ 异常: {e}")
            failed += 1

        print(f"{'─'*50}\n")

        # 收集结果（变量已在 try 前初始化，不会 NameError）
        results.append({
            "index": i,
            "query": query,
            "agent": agent,
            "status": status,
            "elapsed": elapsed,
            "sql": sql,
            "response": response,
        })

    # ── 汇总 ──
    avg_elapsed = sum(r.get("elapsed", 0) for r in results) / total if total else 0
    print(f"{'='*60}")
    print(f"  批量测试完成")
    print(f"{'='*60}")
    print(f"  总计: {total} 条")
    print(f"  通过: {passed} 条 ({passed/total*100:.1f}%)")
    print(f"  失败: {failed} 条 ({failed/total*100:.1f}%)")
    print(f"  平均耗时: {avg_elapsed:.1f}s")
    print(f"{'='*60}")

    # ── 保存结果 ──
    if output_file:
        output_path = Path(output_file)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(results, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            print(f"  结果已保存到: {output_path.resolve()}")
        except (OSError, TypeError) as e:
            print(f"  ⚠️ 结果保存失败: {e}")

    return results


def main():
    parser = argparse.ArgumentParser(description="NeuroSystem 批量 Coordinator 集成测试")
    parser.add_argument("--file", "-f", type=str, default=None,
                        help="从文件加载查询（每行一条），默认加载 tests/sample_queries.txt")
    parser.add_argument("--output", "-o", type=str, help="将结果保存为 JSON 文件")
    parser.add_argument("--brief", "-b", action="store_true", help="简洁模式，只显示摘要")
    parser.add_argument("--max", "-m", type=int, default=0, help="最多运行前 N 条")
    args = parser.parse_args()

    # 加载查询
    if args.file:
        queries = load_queries_from_file(args.file)
        print(f"从文件加载了 {len(queries)} 条查询: {args.file}")
    else:
        # 默认加载 tests/sample_queries.txt
        default_file = PROJECT_ROOT / "tests" / "sample_queries.txt"
        if not default_file.exists():
            print(f"错误: 默认查询文件 {default_file} 不存在")
            print(f"请创建该文件或使用 --file 指定其他文件")
            return
        queries = load_queries_from_file(str(default_file))
        print(f"从默认文件加载了 {len(queries)} 条查询: {default_file.name}")

    if args.max and args.max > 0:
        queries = queries[:args.max]
        print(f"限制前 {args.max} 条")

    if not queries:
        print("没有查询可运行。")
        return

    # 初始化 Coordinator
    print("正在初始化 Coordinator...")
    coordinator = Coordinator()

    # 批量运行
    run_batch(queries, coordinator, brief=args.brief, output_file=args.output)


if __name__ == "__main__":
    main()
