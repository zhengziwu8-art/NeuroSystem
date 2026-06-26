"""
tests/ — 统一测试套件

子文件夹分类:
  smoke/       冒烟测试 — 快速检查基本模块，不依赖外部服务
  integration/ 集成测试 — 依赖真实 DeepSeek API + MySQL
  evaluation/  质量评测 — NL2SQL 准确率评估与 ground-truth 数据集
  unit/        单元测试 — pytest mock 隔离测试，适合 CI 自动化

顶层文件:
  run_all.py   一键运行全部测试（verify + pytest）
  sample_queries.txt  测试查询样本（供 integration/verify_coordinator_batch.py 使用）

集成测试（integration/）:
  verify_coordinator_batch.py  批量 Coordinator 集成测试（原 batch_test.py）
"""

__all__ = [
    "run_all",
]
