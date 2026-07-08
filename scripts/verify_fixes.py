"""验证自检修复后的核心功能"""
import sys

from src.utils.config import settings

def test_sql_executor():
    """测试 SQL 执行器的新功能"""
    from src.services.sql_executor import get_sql_executor
    exe = get_sql_executor()
    
    # 1. 正常查询
    r = exe.execute("SELECT 1 AS test", max_rows=5)
    assert r["success"], f"SELECT 1 failed: {r}"
    assert r["returned"] == 1
    print(f"  [OK] SELECT 1: returned={r['returned']}, total={r['total']}")
    
    # 2. 多语句拦截
    r = exe.execute("SELECT 1; DROP TABLE connection;")
    assert not r["success"], "Multi-statement should be blocked"
    assert "不支持多语句" in r["error"]
    print(f"  [OK] 多语句拦截: {r['error']}")
    
    # 3. 危险关键字拦截
    r = exe.execute("SELECT * FROM connection; INSERT INTO connection VALUES (1)")
    assert not r["success"], "Dangerous keyword should be blocked"
    print(f"  [OK] 危险关键字拦截: {r['error']}")
    
    # 4. 正常 COUNT 查询
    r = exe.execute("SELECT COUNT(*) FROM connection")
    assert r["success"], f"COUNT failed: {r}"
    print(f"  [OK] COUNT: total={r['total']}, key in result: {r['rows']}")
    
    print("  SQL Executor: ALL TESTS PASSED\n")

def test_config():
    """测试配置项"""
    # 1. SYNAPSE_SCALING_FACTOR 存在
    scale = settings.SYNAPSE_SCALING_FACTOR
    assert scale == 0.05, f"Expected 0.05, got {scale}"
    print(f"  [OK] SYNAPSE_SCALING_FACTOR = {scale}")
    
    # 2. CAVE_DATASTACK 已修复为 public
    ds = settings.CAVE_DATASTACK
    assert ds == "flywire_fafb_public", f"Expected flywire_fafb_public, got {ds}"
    print(f"  [OK] CAVE_DATASTACK = {ds}")
    
    # 3. CHROMA_PERSIST_DIR
    print(f"  [OK] CHROMA_PERSIST_DIR = {settings.CHROMA_PERSIST_DIR}")
    
    # 4. API key 已配置
    key = settings.DEEPSEEK_API_KEY
    assert len(key) > 10, "API key 未配置!"
    print(f"  [OK] DEEPSEEK_API_KEY 已配置: starts with {key[:10]}...")
    
    print("  Config: ALL TESTS PASSED\n")

def test_parameter_mapper():
    """测试参数映射器使用正确的 scaling factor"""
    from src.services.parameter_mapping import get_parameter_mapper
    mapper = get_parameter_mapper()
    
    # 验证使用 SYNAPSE_SCALING_FACTOR (0.05)
    assert mapper.synapse_weight_scale == 0.05, f"Expected 0.05, got {mapper.synapse_weight_scale}"
    print(f"  [OK] synapse_weight_scale = {mapper.synapse_weight_scale}")
    
    # 验证权重映射
    w = mapper.map_synapse_count_to_weight(100, "ACH")
    assert w == 5.0, f"100 * 0.05 = 5.0, got {w}"
    print(f"  [OK] weight(100, ACH) = {w}")
    
    # 抑制性递质
    w_gaba = mapper.map_synapse_count_to_weight(100, "GABA")
    assert w_gaba == -5.0, f"Expected -5.0, got {w_gaba}"
    print(f"  [OK] weight(100, GABA) = {w_gaba}")
    
    # 调质性递质
    w_dop = mapper.map_synapse_count_to_weight(100, "DOP")
    assert w_dop == 2.5, f"100 * 0.05 * 0.5 = 2.5, got {w_dop}"
    print(f"  [OK] weight(100, DOP) = {w_dop}")
    
    print("  Parameter Mapper: ALL TESTS PASSED\n")

def test_db_schema_cache():
    """测试 schema 缓存"""
    from src.tools.db_schema import get_db_schema, _schema_cache, _CACHE_TTL
    import time
    
    # 第一次调用
    _schema_cache["text"] = ""
    t0 = time.time()
    s1 = get_db_schema()
    t1 = time.time()
    assert len(s1) > 100, f"Schema too short: {len(s1)} chars"
    print(f"  [OK] 首次获取 schema: {len(s1)} chars, {t1-t0:.2f}s")
    
    # 第二次调用（应从缓存）
    t2 = time.time()
    s2 = get_db_schema()
    t3 = time.time()
    assert s1 == s2, "Cache returned different schema!"
    assert (t3 - t2) < 0.1, f"Cache should be < 0.1s, got {t3-t2:.2f}s"
    print(f"  [OK] 缓存命中: 耗时 {t3-t2:.4f}s")
    
    print("  DB Schema Cache: ALL TESTS PASSED\n")

if __name__ == "__main__":
    print("=" * 60)
    print("NeuroSystem 自检修复验证")
    print("=" * 60)
    try:
        test_config()
        test_sql_executor()
        test_parameter_mapper()
        test_db_schema_cache()
        print("=" * 60)
        print("ALL TESTS PASSED")
        print("=" * 60)
    except AssertionError as e:
        print(f"FAILED: {e}")
        sys.exit(1)
