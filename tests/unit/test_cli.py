from app.cli import _load_handlers, build_parser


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
