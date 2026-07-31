import pandas as pd

from ui.components import _html_embed_source, _table_frame


def test_table_frame_accepts_record_rows():
    frame = _table_frame([
        {"root_id": 101, "synapse_count": 12},
        {"root_id": 202, "synapse_count": 7},
    ])

    assert isinstance(frame, pd.DataFrame)
    assert frame.columns.tolist() == ["root_id", "synapse_count"]
    assert frame.shape == (2, 2)


def test_table_frame_rejects_scalar_metadata():
    assert _table_frame({"dataset": "public"}) is None
    assert _table_frame([]) is None


def test_html_embed_source_prefers_existing_local_html(tmp_path):
    html = tmp_path / "viewer.html"
    html.write_text("<html><body>3D viewer</body></html>", encoding="utf-8")

    source, note = _html_embed_source({"html_path": str(html)})

    assert source.resolve() == html.resolve()
    assert "本地 HTML" in note


def test_html_embed_source_resolves_artifact_url_to_local_file(tmp_path, monkeypatch):
    visualizations = tmp_path / "data" / "visualizations"
    visualizations.mkdir(parents=True)
    html = visualizations / "flywire_123_mesh.html"
    html.write_text("<html><body>cached viewer</body></html>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    source, note = _html_embed_source(
        {"artifact_urls": {"html": "/visualize/artifact/flywire_123_mesh.html"}}
    )

    assert source.resolve() == html.resolve()
    assert "本地 HTML" in note


def test_html_embed_source_recovers_stale_html_path_by_filename(tmp_path, monkeypatch):
    visualizations = tmp_path / "data" / "visualizations"
    visualizations.mkdir(parents=True)
    html = visualizations / "flywire_456_mesh.html"
    html.write_text("<html><body>moved viewer</body></html>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    source, note = _html_embed_source(
        {"html_path": r"E:\old_project\data\visualizations\flywire_456_mesh.html"}
    )

    assert source.resolve() == html.resolve()
    assert "本地 HTML" in note
