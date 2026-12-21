import json

from app.cli import _load_handlers, build_parser, main


def test_cli_parser_exposes_list_show_run_replay_and_export():
    parser = build_parser()
    assert parser.parse_args(["list"]).command == "list"
    assert parser.parse_args(["show", "sample", "--version", "1"]).command == "show"
    assert parser.parse_args(["run", "sample", "--version", "1", "--handlers", "tests.handlers:build"]).command == "run"
    assert parser.parse_args(["replay", "run-id", "--handlers", "tests.handlers:build"]).command == "replay"
    assert parser.parse_args(["export", "run-id", "--output", "report.json"]).command == "export"


def test_handler_factory_requires_module_callable_syntax():
    try:
        _load_handlers("invalid")
    except ValueError as exc:
        assert "module:callable" in str(exc)
    else:
        raise AssertionError("invalid handler factory syntax was accepted")


def test_cli_list_smoke_prints_persisted_scenario_versions(monkeypatch, capsys):
    class Result:
        def all(self):
            return [
                ("authorization-retry", "Authorization retry", 2),
                ("authorization-retry", "Authorization retry", 1),
            ]

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, _statement):
            return Result()

    monkeypatch.setattr("app.cli.SessionLocal", lambda: Session())

    assert main(["list"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == [
        {"scenario_id": "authorization-retry", "name": "Authorization retry", "version": 2},
        {"scenario_id": "authorization-retry", "name": "Authorization retry", "version": 1},
    ]
