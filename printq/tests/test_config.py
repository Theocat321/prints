import json

import pytest

from printq import cli, config, printer


def test_moonraker_from_env(monkeypatch):
    monkeypatch.setenv("PRINTQ_MOONRAKER", "http://printer.local:7125/")
    assert config.moonraker() == "http://printer.local:7125"


def test_moonraker_from_config_file(monkeypatch):
    monkeypatch.delenv("PRINTQ_MOONRAKER", raising=False)
    (config.home() / "config.json").write_text(json.dumps({"moonraker": "http://10.0.0.5:7125"}))
    assert config.moonraker() == "http://10.0.0.5:7125"


def test_moonraker_missing_is_clear_error(monkeypatch):
    monkeypatch.delenv("PRINTQ_MOONRAKER", raising=False)
    with pytest.raises(printer.PrinterError, match="printq config --moonraker"):
        printer.status()


def test_cli_config_sets_moonraker(monkeypatch, capsys):
    monkeypatch.delenv("PRINTQ_MOONRAKER", raising=False)
    cli.main(["config", "--moonraker", "http://10.0.0.9:7125"])
    assert config.moonraker() == "http://10.0.0.9:7125"
