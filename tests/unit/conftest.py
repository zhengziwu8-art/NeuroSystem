"""
pytest 共享 fixture
"""
import sys
from pathlib import Path
import pytest

# 确保 src 在导入路径中
PROJECT_ROOT = Path(__file__).parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
