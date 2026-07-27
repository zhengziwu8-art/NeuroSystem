from __future__ import annotations

from pathlib import Path

import main


def test_project_python_prefers_workspace_virtual_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)
    candidate = (
        tmp_path / ".venv" / "Scripts" / "python.exe"
        if main.sys.platform == "win32"
        else tmp_path / ".venv" / "bin" / "python"
    )
    candidate.parent.mkdir(parents=True)
    candidate.touch()

    assert Path(main._project_python()) == candidate


def test_streamlit_command_uses_project_python_module(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(main, "_project_python", lambda: "project-python")

    command = main._streamlit_command("--logger.level=info")

    assert command == [
        "project-python",
        "-m",
        "streamlit",
        "run",
        str(tmp_path / "ui" / "app.py"),
        "--logger.level=info",
    ]
