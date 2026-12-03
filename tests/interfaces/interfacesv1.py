from tests.supportv1 import *


def test_cli(tmp_path, capsys):
    args = ["--db", str(tmp_path / "demo.sqlite"), "ledger"]
    file = tmp_path / "fixture.json"
    for command, obj in [("add-source", SOURCE), ("add-claim", CLAIM)]:
        file.write_text(json.dumps(obj))
        assert main([*args, command, str(file)]) == 0
    assert main([*args, "show", "CLM-fixture"]) == 0
    for text, code in [("CLM-fixture", 0), ("CLM-missing", 1)]:
        file.write_text(text)
        assert main([*args, "check-text", str(file)]) == code
    assert "CLM-missing" in capsys.readouterr().out


def test_mcp_stdio():
    messages = [dict(jsonrpc="2.0", id=i, method=m) for i, m in enumerate(["initialize", "tools/list"])]
    response = subprocess.run([Path(sys.executable).with_name("medsci-forge-mcp")],
                              input="".join(json.dumps(m) + "\n" for m in messages),
                              text=True, capture_output=True, check=True, timeout=5)
    handshake, listing = map(json.loads, response.stdout.splitlines())
    assert handshake["result"]["capabilities"] == {"tools": {}}
    assert listing["result"] == {"tools": []}
