"""
生成中期报告用图表
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import matplotlib
matplotlib.use("Agg")  # 无头模式
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import json, os, subprocess, time
from pathlib import Path

# ── 尝试设置中文字体 ──────────────────────────────
ZH_FONT = None
for candidate in [
    "Microsoft YaHei", "SimHei", "WenQuanYi Micro Hei",
    "PingFang SC", "Noto Sans CJK SC", "Segoe UI Emoji",
]:
    try:
        fm.findfont(candidate, fallback_to_default=False)
        ZH_FONT = candidate
        break
    except Exception:
        continue
if ZH_FONT:
    plt.rcParams["font.sans-serif"] = [ZH_FONT]
plt.rcParams["axes.unicode_minus"] = False

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "charts"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print(f"中文字体: {ZH_FONT or '未找到（使用默认）'}")
print(f"输出目录: {OUTPUT_DIR}")

# MySQL 连接由外部确保，不再自动启动

# ── Chart 1: 模块代码分布（水平条形图）────────────
def chart_module_distribution():
    modules = ["services", "agents", "tests", "retrieval", "llm",
               "analysis", "ui", "tools", "utils", "scripts", "schemas"]
    lines = [1504, 893, 858, 629, 564, 432, 323, 214, 207, 195, 67]
    colors = plt.cm.Blues(np.linspace(0.3, 0.9, len(modules)))

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(modules, lines, color=colors, edgecolor="white", height=0.6)
    for bar, val in zip(bars, lines):
        ax.text(bar.get_width() + 15, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=10, fontweight="bold")
    ax.set_xlabel("代码行数", fontsize=12)
    ax.set_title("NeuroSystem 各模块代码量分布", fontsize=14, fontweight="bold", pad=15)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xlim(0, max(lines) * 1.18)
    plt.tight_layout()
    path = OUTPUT_DIR / "module_distribution.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 2: 数据库表记录数（柱状图）───────────────
def chart_database_tables(db_data: dict):
    tables = list(db_data.keys())
    counts = list(db_data.values())
    colors = ["#4f6ef7", "#6c9fff", "#8fc9ff", "#b0d4ff"]

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(tables, counts, color=colors, edgecolor="white", width=0.55)
    for bar, val in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(counts) * 0.02,
                f"{val:,}", ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax.set_ylabel("记录数", fontsize=12)
    ax.set_title("FlyWire 连接组数据库核心表", fontsize=14, fontweight="bold", pad=15)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    # 格式化 Y 轴
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    plt.tight_layout()
    path = OUTPUT_DIR / "database_tables.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 3: 测试结果（饼图 + 柱状图）─────────────
def chart_test_results(passed=21, errors=5):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))

    # 左：饼图
    labels = ["通过", "环境错误\n(Windows临时文件权限)"]
    sizes = [passed, errors]
    colors = ["#2ecc71", "#f39c12"]
    explode = (0, 0.08)
    ax1.pie(sizes, explode=explode, labels=labels, colors=colors,
            autopct="%1.1f%%", startangle=90, textprops={"fontsize": 11})
    ax1.set_title("pytest 测试结果", fontsize=13, fontweight="bold")

    # 右：柱状图
    categories = ["重试\n装饰器", "SQL\n执行器", "Coordinator\n路由", "记忆\n存储", "总计"]
    cat_pass = [4, 5, 3, 5, 17]
    cat_error = [0, 0, 0, 5, 5]
    x = np.arange(len(categories))
    width = 0.35
    bars1 = ax2.bar(x - width / 2, cat_pass, width, label="通过", color="#2ecc71", edgecolor="white")
    bars2 = ax2.bar(x + width / 2, cat_error, width, label="环境错误", color="#f39c12", edgecolor="white")
    for bar, val in zip(bars1, cat_pass):
        if val > 0:
            ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2,
                    str(val), ha="center", fontsize=9, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(categories, fontsize=9)
    ax2.set_ylabel("测试用例数", fontsize=11)
    ax2.set_title("各模块测试分布", fontsize=13, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    path = OUTPUT_DIR / "test_results.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 4: Chroma 规则分布（雷达/柱状图）───────
def chart_rule_distribution():
    rules = {"nl2sql": 10, "flywire_query": 9, "run_simulation": 4,
             "analyze_architecture": 4, "chat": 4}
    tools = list(rules.keys())
    counts = list(rules.values())
    colors = ["#e74c3c", "#3498db", "#2ecc71", "#f39c12", "#9b59b6"]

    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(tools, counts, color=colors, edgecolor="white", width=0.5)
    for bar, val in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2,
                str(val), ha="center", fontsize=12, fontweight="bold")
    ax.set_ylabel("规则数", fontsize=12)
    ax.set_title("动态规则注入 — 各工具规则分布", fontsize=14, fontweight="bold", pad=15)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_ylim(0, max(counts) * 1.35)
    plt.tight_layout()
    path = OUTPUT_DIR / "rule_distribution.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 5: 系统架构概览图（Graphviz 专业版）───
def chart_architecture_overview():
    """使用 Graphviz 生成论文级架构图（5 层分层布局）"""
    try:
        from graphviz import Digraph
    except ImportError:
        print("  ⏭️ graphviz Python 包未安装，跳过架构图")
        return None

    dot = Digraph(
        "NeuroSystem",
        filename=str(OUTPUT_DIR / "architecture_overview"),
        format="png",
        directory=str(OUTPUT_DIR),
    )

    dot.attr(
        rankdir="TB",
        splines="ortho",
        nodesep="0.6",
        ranksep="0.7",
        fontname="Microsoft YaHei",
        fontsize="12",
        label="NeuroSystem 系统架构",
        labelloc="t",
        labeljust="c",
        bgcolor="#fcfcfc",
        pad="0.5",
    )

    # ── 默认节点样式 ────────────────────────────
    dot.attr("node", shape="box", style="rounded,filled", fontname="Microsoft YaHei", fontsize="10")

    # ── 配色 ────────────────────────────────────
    PRES_COLOR = "#D6EAF8"     # 浅蓝 — 入口
    ROUTER_COLOR = "#FAD7A0"   # 橙色 — 路由
    AGENT_COLOR = "#D5F5E3"    # 浅绿 — Agent
    SVC_COLOR = "#EBF5FB"      # 更浅蓝 — 服务
    DATA_COLOR = "#FDEDEC"     # 浅红 — 基础设施
    CLUSTER_BG = "#f5f5f5"

    # ── Layer 1: Presentation ───────────────────
    with dot.subgraph(name="cluster_presentation") as c:
        c.attr(label="Presentation Layer", style="rounded,dashed", color="#bbbbbb",
               bgcolor=CLUSTER_BG, fontsize="11", fontcolor="#666666")
        c.node("main", "main.py\nStreamlit UI", fillcolor=PRES_COLOR, width="1.8")
        c.node("api", "FastAPI\nAPI 网关", fillcolor=PRES_COLOR, width="1.8")

    # ── Layer 2: Coordinator ───────────────────
    with dot.subgraph(name="cluster_coordinator") as c:
        c.attr(label="Coordinator Layer", style="rounded,dashed", color="#bbbbbb",
               bgcolor=CLUSTER_BG, fontsize="11", fontcolor="#666666")
        c.node("coordinator",
               "Coordinator v3\nFunction Calling 路由中枢",
               fillcolor=ROUTER_COLOR, shape="box", width="4.0", height="0.9",
               fontsize="11", fontname="Microsoft YaHei")

    # ── Layer 3: Agent ─────────────────────────
    with dot.subgraph(name="cluster_agent") as c:
        c.attr(label="Agent Layer", style="rounded,dashed", color="#bbbbbb",
               bgcolor=CLUSTER_BG, fontsize="11", fontcolor="#666666")
        c.node("neuro",  "NeuroscienceAgent\nNL2SQL 生成 + 执行", fillcolor=AGENT_COLOR)
        c.node("fly",    "FlyWireAgent\n连接查询 / Brian2 仿真", fillcolor=AGENT_COLOR)
        c.node("analysis_agent", "AnalysisAgent\nAST 架构分析", fillcolor=AGENT_COLOR)
        c.node("chat",   "ChatAgent\n三源 RAG 问答", fillcolor=AGENT_COLOR)

    # ── Layer 4: Service ───────────────────────
    with dot.subgraph(name="cluster_service") as c:
        c.attr(label="Service Layer", style="rounded,dashed", color="#bbbbbb",
               bgcolor=CLUSTER_BG, fontsize="11", fontcolor="#666666")
        c.node("sql_exec",  "SQL Executor", fillcolor=SVC_COLOR)
        c.node("cave_svc",  "CAVE Client", fillcolor=SVC_COLOR)
        c.node("brian",     "Brian2 Runner", fillcolor=SVC_COLOR)
        c.node("codegen",   "Code Generator", fillcolor=SVC_COLOR)

    # ── Layer 5: Infrastructure ────────────────
    with dot.subgraph(name="cluster_data") as c:
        c.attr(label="Infrastructure Layer", style="rounded,dashed", color="#bbbbbb",
               bgcolor=CLUSTER_BG, fontsize="11", fontcolor="#666666")
        c.node("mysql",   "MySQL\nconnection 104 万行", shape="cylinder", fillcolor=DATA_COLOR)
        c.node("chroma",  "ChromaDB\n对话 441 条 / 规则 35 条", shape="cylinder", fillcolor=DATA_COLOR)
        c.node("deepseek","DeepSeek API\ndeepseek-chat", shape="cylinder", fillcolor=DATA_COLOR)
        c.node("flydb",   "FlyWire Cloud\n连接组数据", shape="cylinder", fillcolor=DATA_COLOR)

    # ── 连线 ────────────────────────────────────
    # Presentation → Coordinator
    dot.edge("main", "coordinator")
    dot.edge("api", "coordinator")

    # Coordinator → Agents
    for agent in ["neuro", "fly", "analysis_agent", "chat"]:
        dot.edge("coordinator", agent)

    # Agents → Services
    dot.edge("neuro", "sql_exec")
    dot.edge("fly", "cave_svc")
    dot.edge("analysis_agent", "brian")
    dot.edge("chat", "codegen")

    # Services → Infrastructure
    dot.edge("sql_exec", "mysql")
    dot.edge("cave_svc", "flydb")
    dot.edge("brian", "deepseek")
    dot.edge("codegen", "chroma")

    # ── 底部标注 ────────────────────────────────
    dot.attr("node", shape="plaintext", fontsize="9", fillcolor="none")
    dot.node("stats",
             "69 源文件  |  7,603 行代码  |  4 个 Agent  |  5 个 FC 工具  |  21/26 测试通过")

    # ── 尝试渲染 ────────────────────────────────
    import subprocess, shutil
    dot_path = Path(OUTPUT_DIR) / "architecture_overview.dot"
    dot.save()  # 始终保存 DOT 源码

    dot_bin = shutil.which("dot")
    if not dot_bin:
        # 查找常见安装路径
        for candidate in [
            r"C:\Program Files\Graphviz\bin\dot.exe",
            r"C:\Program Files (x86)\Graphviz\bin\dot.exe",
            r"C:\tools\graphviz\bin\dot.exe",
        ]:
            if Path(candidate).exists():
                dot_bin = candidate
                break

    if dot_bin:
        try:
            # 将 dot 所在目录加入 PATH，确保 graphviz Python 包能找到它
            os.environ["PATH"] = str(Path(dot_bin).parent) + os.pathsep + os.environ.get("PATH", "")
            dot.render(engine="dot", format="png", cleanup=False)
            print(f"  ✅ architecture_overview.png (Graphviz)")
            return OUTPUT_DIR / "architecture_overview.png"
        except Exception as e:
            print(f"  ⚠️ Graphviz 渲染失败: {e}")
    else:
        print(f"  ⚠️ Graphviz (dot) 未安装，已保存 DOT 源文件到 {dot_path.name}")
        print(f"     请安装 Graphviz: https://graphviz.org/download/")
        print(f"     然后运行: dot -Tpng -o docs/charts/architecture_overview.png {dot_path.name}")

    # fallback: 返回 None（后续跳过）
    return None


# ── Chart 6: 项目演进时间线 ───────────────────────
def chart_timeline():
    milestones = [
        ("v0.0.1\n初始原型", 1, "DeepSeek API 集成\n基础 Agent 框架"),
        ("v0.0.2\n功能扩展", 2, "NL2SQL 链路\n仿真生成 + 3D 可视化"),
        ("v0.1.0\n架构升级", 3, "Multi-Agent 架构\nv2 关键词路由 + UI"),
        ("v0.1.1\n体验优化", 4, "CSS 重构\n一键启动 + Bug 修复"),
        ("v0.2.0\n架构重构", 5, "v3 Function Calling\n死代码清理 + 测试框架"),
        ("v0.2.1\n智能增强", 6, "规则注入引擎\nBaseAgent 统一收敛"),
    ]

    fig, ax = plt.subplots(figsize=(14, 5.5))
    ax.set_xlim(0, 7)
    ax.set_ylim(0, 6)
    ax.axis("off")

    # 时间线
    ax.plot(range(1, 7), [1.5] * 6, "o-", color="#4f6ef7", lw=3, markersize=12, zorder=5)

    # 里程碑节点
    for i, (name, x, desc) in enumerate(milestones):
        # 节点圆
        ax.scatter(x, 1.5, s=300, color="#4f6ef7", zorder=6, edgecolors="white", linewidth=2)
        # 版本号在上方/下方交替
        offset = 1.0 if i % 2 == 0 else -1.0
        va = "bottom" if offset > 0 else "top"
        ax.text(x, 1.5 + offset * 0.6, name, ha="center", va=va,
                fontsize=8, fontweight="bold", color="#2c3e50",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#eef2ff",
                          edgecolor="#4f6ef7", alpha=0.9))
        # 描述在版本号外侧
        desc_y = 1.5 + offset * 1.3
        ax.text(x, desc_y, desc, ha="center", va=va,
                fontsize=7.5, color="#555",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white",
                          edgecolor="#ddd", alpha=0.8))

    # 标题
    ax.text(3.5, 5.0, "NeuroSystem 项目演进时间线", fontsize=15,
            fontweight="bold", ha="center", color="#2c3e50")
    ax.text(3.5, 4.5, "从原型到工业级 AI Agent 系统的迭代历程", fontsize=10,
            ha="center", color="#888")

    plt.tight_layout()
    path = OUTPUT_DIR / "timeline.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 7: NL2SQL 链路线上图 ────────────────────
def chart_nl2sql_flow():
    fig, ax = plt.subplots(figsize=(12, 3.5))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 2.5)
    ax.axis("off")

    steps = [
        ("用户输入\n自然语言", "#4f6ef7"),
        ("Coordinator\nFC 意图识别", "#6c9fff"),
        ("Neuroscience\nAgent", "#8fc9ff"),
        ("LLM 生成\nSQL", "#a8d8ea"),
        ("MySQL\n执行", "#c8e6c9"),
        ("格式化\n结果返回", "#81c784"),
    ]

    box_w = 1.6
    box_h = 0.9

    for i, (label, color) in enumerate(steps):
        x = 0.5 + i * 2.0
        y = 0.8
        rect = plt.Rectangle((x, y), box_w, box_h, facecolor=color, edgecolor="white",
                              linewidth=2, alpha=0.85)
        ax.add_patch(rect)
        ax.text(x + box_w / 2, y + box_h / 2, label, ha="center", va="center",
                fontsize=8.5, fontweight="bold", color="white")

        if i < len(steps) - 1:
            ax.annotate("", xy=(x + box_w + 0.1, y + box_h / 2),
                        xytext=(x + box_w - 0.1, y + box_h / 2),
                        arrowprops=dict(arrowstyle="->", color="#999", lw=2))

    # 时序标注
    ax.text(0.5 + box_w / 2, 2.2, "t ≈ 0s", ha="center", fontsize=8, color="#999")
    ax.text(4.5 + box_w / 2, 2.2, "t ≈ 0.5s", ha="center", fontsize=8, color="#999")
    ax.text(8.5 + box_w / 2, 2.2, "t ≈ 4s", ha="center", fontsize=8, color="#999")
    ax.text(10.5 + box_w / 2, 2.2, "t ≈ 5s", ha="center", fontsize=8, color="#999")

    ax.set_title("NL2SQL 请求处理链路（平均响应 5.1 秒）", fontsize=13, fontweight="bold", pad=10)

    plt.tight_layout()
    path = OUTPUT_DIR / "nl2sql_flow.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── Chart 8: 总览数据卡片 ─────────────────────────
def chart_summary_card():
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.axis("off")

    cards = [
        ("[F]", "69", "源文件", "#4f6ef7"),
        ("[L]", "7,603", "代码行", "#6c9fff"),
        ("[A]", "4", "Agent", "#8fc9ff"),
        ("[T]", "5", "FC 工具", "#a8d8ea"),
        ("[D]", "4", "数据库表", "#c8e6c9"),
        ("[C]", "104万", "连接记录", "#81c784"),
        ("[M]", "441", "记忆条目", "#f39c12"),
        ("[R]", "35", "业务规则", "#e74c3c"),
        ("[P]", "21/26", "测试通过", "#2ecc71"),
    ]

    cols = 3
    for i, (emoji, num, label, color) in enumerate(cards):
        row = i // cols
        col = i % cols
        x = col * 3.4 + 0.5
        y = 3.2 - row * 1.5

        ax.text(x + 0.7, y + 0.3, emoji, fontsize=24, ha="center", va="center")
        ax.text(x + 0.7, y - 0.15, num, fontsize=20, fontweight="bold",
                color=color, ha="center", va="center")
        ax.text(x + 0.7, y - 0.55, label, fontsize=9, color="#666",
                ha="center", va="center")

    ax.set_title("NeuroSystem 项目数据总览", fontsize=15, fontweight="bold", pad=10)
    fig.subplots_adjust(left=0.05, right=0.95, top=0.85, bottom=0.05)
    path = OUTPUT_DIR / "summary_card.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✅ {path.name}")
    return path


# ── 执行 ─────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("生成中期报告图表...")
    print("=" * 50)

    paths = []

    paths.append(chart_module_distribution())
    paths.append(chart_test_results())
    paths.append(chart_rule_distribution())
    arch_path = chart_architecture_overview()
    if arch_path:
        paths.append(arch_path)
    paths.append(chart_timeline())
    paths.append(chart_nl2sql_flow())
    paths.append(chart_summary_card())

    # 数据库图表（尝试连接，不再自动启动 MySQL）
    try:
        import pymysql
        from src.utils.config import settings
        conn = pymysql.connect(host=settings.DB_HOST, port=settings.DB_PORT,
            user=settings.DB_USER, password=settings.DB_PASSWORD,
            database=settings.DB_NAME, connect_timeout=3)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM connection"); conn_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM neurons"); neur_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM names"); names_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM classification"); class_count = cur.fetchone()[0]
        conn.close()
        paths.append(chart_database_tables({
            "connection\n(连接)": conn_count,
            "neurons\n(神经元)": neur_count,
            "names\n(名称)": names_count,
            "classification\n(分类)": class_count,
        }))
    except Exception as e:
        print(f"  ⏭️ 数据库图表跳过 (MySQL未运行): {e}")

    print()
    print("=" * 50)
    print(f"共生成 {len(paths)} 张图表")
    print(f"保存位置: {OUTPUT_DIR}")
    print("=" * 50)
