import json
import re
import threading
import urllib.request
from pathlib import Path

import backup
import database
import monitor
import paths
import server


def _isolate_paths(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(paths, "DB_PATH", tmp_path / "promos.db")
    monkeypatch.setattr(paths, "SESSION_PATH", tmp_path / "monitor_session")
    monkeypatch.setattr(paths, "SESSION_FILE", tmp_path / "monitor_session.session")
    monkeypatch.setattr(paths, "LOG_FILE", tmp_path / "monitor.log")
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "promos.db")
    monkeypatch.setattr(server, "RULES_FILE", tmp_path / "rules.json")
    monkeypatch.setattr(
        backup,
        "BACKUP_FILES",
        (
            ("promos.db", tmp_path / "promos.db"),
            (".env", tmp_path / ".env"),
            ("monitor_session.session", tmp_path / "monitor_session.session"),
            ("rules.json", tmp_path / "rules.json"),
        ),
    )


def test_evaluate_rules_any_all_exclude_and_price():
    rules = [
        {
            "id": "1",
            "name": "Monitores",
            "enabled": True,
            "keywords": ["monitor", "144hz"],
            "excludeKeywords": ["suporte"],
            "matchMode": "all",
            "minPrice": 500,
            "maxPrice": 2000,
        },
        {
            "id": "2",
            "name": "SSD",
            "enabled": True,
            "keywords": ["nvme", "ssd"],
            "excludeKeywords": [],
            "matchMode": "any",
            "minPrice": None,
            "maxPrice": None,
        },
        {
            "id": "3",
            "name": "Disabled",
            "enabled": False,
            "keywords": ["iphone"],
            "excludeKeywords": [],
            "matchMode": "any",
        },
    ]

    assert monitor.evaluate_rules("Monitor Gamer 144Hz R$ 999", 999.0, rules) == [
        "monitor",
        "144hz",
    ]
    assert monitor.evaluate_rules("Monitor 60Hz R$ 999", 999.0, rules) == []
    assert monitor.evaluate_rules("Suporte para Monitor 144Hz R$ 999", 999.0, rules) == []
    assert monitor.evaluate_rules("Monitor 144Hz R$ 300", 300.0, rules) == []
    assert monitor.evaluate_rules("Monitor 144Hz R$ 2500", 2500.0, rules) == []
    assert monitor.evaluate_rules("SSD 1TB em oferta", None, rules) == ["ssd"]
    assert monitor.evaluate_rules("iPhone 15 Pro", 5000.0, rules) == []


def test_evaluate_rules_fallback_keywords():
    pattern = re.compile(r"\b(?:monitor|teclado)\b", re.IGNORECASE)
    assert monitor.evaluate_rules("Promo de Teclado mecanico", None, [], pattern) == [
        "teclado"
    ]
    assert monitor.evaluate_rules("Mouse sem fio", None, [], pattern) == []


def test_evaluate_rules_accent_and_case_normalization():
    rules = [
        {
            "id": "1",
            "name": "Cabelo",
            "enabled": True,
            "keywords": ["mascara"],
            "excludeKeywords": [],
            "matchMode": "any",
        }
    ]
    assert monitor.evaluate_rules("Promocao mascara capilar", None, rules) == ["mascara"]
    assert monitor.evaluate_rules("Promocao MASCARA capilar", None, rules) == ["mascara"]
    assert monitor.evaluate_rules("Promocao máscara capilar", None, rules) == ["mascara"]
    assert monitor.evaluate_rules("Promocao MÁSCARA capilar", None, rules) == ["mascara"]
    assert monitor.evaluate_rules("Promocao máscar capilar", None, rules) == []


def test_backup_export_and_import(tmp_path: Path, monkeypatch):
    _isolate_paths(tmp_path, monkeypatch)
    database.init_db()
    database.insert_promo("Canal Teste", "Monitor 144Hz R$ 899,90", "https://ex.com", "monitor")
    paths.ENV_FILE.write_text("NTFY_TOPIC=meu-topico\n", encoding="utf-8")
    (tmp_path / "rules.json").write_text(json.dumps([{"id": "1", "enabled": True, "keywords": ["monitor"]}]), encoding="utf-8")

    zip_path = backup.export_backup(tmp_path / "backup.zip")
    assert zip_path.exists()

    # Clear target files and restore
    paths.ENV_FILE.unlink()
    (tmp_path / "rules.json").unlink()
    restored = backup.import_backup(zip_path)
    assert "promos.db" in restored
    assert ".env" in restored
    assert "rules.json" in restored
    assert "meu-topico" in paths.ENV_FILE.read_text(encoding="utf-8")


def test_server_api_endpoints(tmp_path: Path, monkeypatch):
    _isolate_paths(tmp_path, monkeypatch)
    database.init_db()
    promo_id = database.insert_promo(
        "Canal Promo",
        "Monitor LG 27 R$ 1.199,00",
        "https://exemplo.com/lg",
        "monitor",
    )

    httpd = server.create_server("127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_port}"

    try:
        def get_json(path: str):
            with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                assert resp.status == 200
                return json.loads(resp.read().decode("utf-8"))

        def post_json(path: str, payload):
            req = urllib.request.Request(
                f"{base}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                assert resp.status == 200
                return json.loads(resp.read().decode("utf-8"))

        status = get_json("/api/status")
        assert status["app"] == "Telo"

        post_json("/api/config", {"NTFY_TOPIC": "abc", "AUTO_START": "true"})
        cfg = get_json("/api/config")
        assert cfg["NTFY_TOPIC"] == "abc"
        assert cfg["AUTO_START"] == "true"

        post_json(
            "/api/rules",
            [{"id": "r1", "name": "Mon", "enabled": True, "keywords": ["monitor", "ultrawide"]}],
        )
        rules = get_json("/api/rules")
        assert len(rules) == 1
        cfg_after_rules = get_json("/api/config")
        assert "monitor" in cfg_after_rules["KEYWORDS"]

        promos = get_json("/api/promos?limit=10")
        assert len(promos) == 1
        history = get_json(f"/api/promos/history?promo_id={promo_id}")
        assert len(history) == 1
        assert history[0]["price"] == 1199.0

        logs = get_json("/api/logs")
        assert isinstance(logs, list)
    finally:
        httpd.shutdown()
        httpd.server_close()
