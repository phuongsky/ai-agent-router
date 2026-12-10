import json
from pathlib import Path
from uto.adapters import core


def test_json_merge_preserves_existing_servers(tmp_path):
    target = tmp_path / 'mcp_config.json'
    target.write_text(json.dumps({'mcpServers': {'other': {'command': 'node'}}}), encoding='utf-8')
    result = core.merge_json_config(target, {'command': 'python', 'args': ['-m', 'uto.server']})
    data = json.loads(target.read_text(encoding='utf-8'))
    assert result == 'written'
    assert 'other' in data['mcpServers']
    assert 'uto' in data['mcpServers']
    assert target.with_suffix('.json.uto-backup').exists()


def test_existing_uto_is_not_overwritten(tmp_path):
    target = tmp_path / 'mcp_config.json'
    original = {'mcpServers': {'uto': {'command': 'custom-python', 'args': ['custom']}}}
    target.write_text(json.dumps(original), encoding='utf-8')
    result = core.merge_json_config(target, {'command': 'python', 'args': []})
    assert result == 'skipped-existing'
    assert json.loads(target.read_text(encoding='utf-8')) == original


def test_malformed_json_fails_closed(tmp_path):
    target = tmp_path / 'mcp_config.json'
    target.write_text('{broken', encoding='utf-8')
    try:
        core.merge_json_config(target, {'command': 'python', 'args': []})
    except ValueError:
        pass
    else:
        raise AssertionError('Expected malformed JSON to fail closed')
    assert target.read_text(encoding='utf-8') == '{broken'


def test_artifacts_are_separate_and_idempotent(tmp_path, monkeypatch):
    root = tmp_path / 'uto-root'
    (root / '.venv/Scripts').mkdir(parents=True)
    (root / '.venv/Scripts/python.exe').write_text('', encoding='utf-8')
    output = tmp_path / 'generated'
    first = core.build_artifacts(root, output)
    second = core.build_artifacts(root, output)
    assert 'antigravity.mcp_config.json' in first
    assert 'claude.project.mcp.json' in first
    assert 'codex.config.toml' in first
    assert second['antigravity.mcp_config.json'] == 'existing artifact preserved'
    codex = (output / 'codex.config.toml').read_text(encoding='utf-8')
    assert '[mcp_servers.uto]' in codex
