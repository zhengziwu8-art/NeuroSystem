"""
[run_all.py] 一键运行所有验证脚本

功能:
  按顺序执行 tests/ 下所有 verify_*.py 脚本，汇总每个脚本
  的执行结果（OK / FAIL），帮助快速定位问题模块。

输入:
  无（自动依次导入并运行各个验证模块的 run() 函数）

输出:
  - 每个脚本的详细运行日志
  - 末尾 Summary 汇总表：
      tests.verify_xxx OK
      tests.verify_yyy FAIL: 错误信息

依赖:
  所有被验证的模块及其传递依赖

使用场景:
  - 修改代码后做回归验证：python tests/run_all.py
  - CI 流水线中作为前置门禁检查

注意:
  该脚本会修改 sys.path 确保 Conda 环境优先级高于用户全局 site-packages，
  避免 caveclient 等库的版本冲突。
"""
import sys
from pathlib import Path
import importlib
import traceback
import site

# Ensure project root is on sys.path so `tests` package can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Reorder sys.path so conda env site-packages comes before user-level
# site-packages (%APPDATA%\Python). This prevents version conflicts
# (e.g. caveclient pulling incompatible requests/urllib3 from user site)
# while still allowing fallback to user site for packages only there.
try:
    user_site = site.getusersitepackages()
    conda_site = None
    for p in sys.path:
        if 'Neurosystem' in p and 'site-packages' in p:
            conda_site = p
            break
    if conda_site and user_site in sys.path:
        # Move user site right after conda site
        sys.path.remove(user_site)
        conda_idx = sys.path.index(conda_site)
        sys.path.insert(conda_idx + 1, user_site)
except Exception:
    pass

SCRIPTS = [
    "tests.smoke.verify_imports",
    "tests.smoke.verify_llm",
    "tests.smoke.verify_simulation_runner",
    "tests.integration.verify_neuroscience_agent",
    "tests.integration.verify_coordinator",
    "tests.evaluation.verify_nl2sql_accuracy",
]

# pytest 测试用例
PYTEST_TARGETS = [
    ("SQL 执行器", "tests/unit/test_sql_executor.py"),
    ("记忆存储", "tests/unit/test_memory_store.py"),
    ("重试装饰器", "tests/unit/test_retry.py"),
    ("Coordinator mock 测试", "tests/unit/test_coordinator.py"),
]


def run():
    import subprocess
    summary = []

    # ── 阶段一：运行 tests 验证模块 ──
    for mod in SCRIPTS:
        print(f"--- Running {mod} ---")
        try:
            m = importlib.import_module(mod)
            if hasattr(m, "run"):
                try:
                    m.run()
                    summary.append((mod, "OK"))
                except Exception as e:
                    print(traceback.format_exc())
                    summary.append((mod, f"FAIL: {e}"))
            else:
                summary.append((mod, "NO_RUN"))
        except Exception as e:
            print(traceback.format_exc())
            summary.append((mod, f"IMPORT_FAIL: {e}"))

    # ── 阶段二：运行 pytest 单元测试 ──
    for name, target in PYTEST_TARGETS:
        print(f"--- Running pytest: {name} ({target}) ---")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", target, "-v", "--tb=short"],
            capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=120,
        )
        if result.returncode == 0:
            summary.append((f"pytest:{name}", "OK"))
        else:
            # 只打印最后几行错误
            lines = result.stdout.strip().split("\n")[-8:]
            error_tail = "\n".join(lines)
            print(error_tail)
            if result.stderr:
                print(result.stderr.strip().split("\n")[-3:])
            summary.append((f"pytest:{name}", f"FAIL (rc={result.returncode})"))

    # ── 汇总 ──
    print("\n" + "=" * 60)
    print("  最终汇总")
    print("=" * 60)
    for mod, status in summary:
        print(f"  {mod:40s} {status}")


if __name__ == "__main__":
    run()
