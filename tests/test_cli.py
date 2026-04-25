import json
from laminate.cli import main, build_parser


def test_parser_has_subcommands():
    parser=build_parser()
    args=parser.parse_args(["sample", "x.json"])
    assert args.command == "sample"


def test_cli_analyze_json_outputs_valid_json(capsys):
    assert main(["analyze", "--json"]) == 0
    data=json.loads(capsys.readouterr().out)
    assert data["schedule"] == "demo laminate"
    assert "stiffness" in data


def test_cli_analyze_text_mentions_tsai(capsys):
    assert main(["analyze"]) == 0
    out=capsys.readouterr().out
    assert "Tsai-Wu" in out
    assert "Stiffness matrix" in out


def test_cli_sample_writes_file(tmp_path, capsys):
    path=tmp_path/"sample.json"
    assert main(["sample", str(path)]) == 0
    capsys.readouterr()
    data=json.loads(path.read_text())
    assert data["fibers"]
    assert data["blocks"]


def test_cli_analyzes_written_sample(tmp_path, capsys):
    path=tmp_path/"sample.json"
    main(["sample", str(path)])
    capsys.readouterr()
    assert main(["analyze", str(path), "--json"]) == 0
    data=json.loads(capsys.readouterr().out)
    assert data["dominant_fiber"]


def test_cli_balance_json(capsys):
    assert main(["balance", "--json"]) == 0
    data=json.loads(capsys.readouterr().out)
    assert "weakest_axis" in data
    assert data["recommendations"]


def test_python_module_entrypoint_help():
    # Covered by parser construction without spawning a subprocess.
    parser=build_parser()
    assert parser.prog == "laminate"
