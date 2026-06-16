"""
规则种子脚本 — 读取 docs/task_rules.md 解析规则，存入 Chroma

用法:
    conda activate Neurosystem
    python scripts/seed_rules.py
"""
import re
import sys
from pathlib import Path

# 确保 src 在导入路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.retrieval.rule_store import get_rule_store
from src.utils.logger import logger


def parse_rules_from_md(md_path: Path) -> list:
    """解析 Markdown 文件，返回 [(tool_name, rule_text, rule_id)] 列表。"""
    text = md_path.read_text(encoding="utf-8")
    rules = []

    # 按 ## 标题分节
    sections = re.split(r'\n## ', text)
    for section in sections:
        if not section.strip():
            continue

        lines = section.strip().split('\n')
        tool_name = lines[0].strip().lower().replace(' ', '_')

        # 收集该节下的所有 - 列表项
        rule_idx = 0
        for line in lines:
            line = line.strip()
            if line.startswith('- '):
                rule_text = line[2:].strip()
                rule_id = f"{tool_name}_{rule_idx:03d}"
                rules.append((tool_name, rule_text, rule_id))
                rule_idx += 1

    return rules


def main():
    md_path = Path(__file__).parent.parent / "docs" / "task_rules.md"
    if not md_path.exists():
        logger.error(f"规则文件不存在: {md_path}")
        return

    rules = parse_rules_from_md(md_path)
    logger.info(f"从 {md_path} 解析到 {len(rules)} 条规则")

    store = get_rule_store()
    imported = 0
    skipped = 0

    for tool_name, rule_text, rule_id in rules:
        try:
            store.store(tool_name, rule_text, rule_id)
            imported += 1
        except Exception as e:
            logger.warning(f"规则 {rule_id} 导入失败: {e}")
            skipped += 1

    logger.info(f"规则导入完成: 新增 {imported}, 跳过 {skipped}, 总计 {store.count}")


if __name__ == "__main__":
    main()
