"""Offline checks for the deploy helpers and go-live triggers (spec 9.2 and 9.3)."""

from __future__ import annotations

import base64
import importlib.util
import io
import urllib.error
from pathlib import Path
from types import ModuleType
from typing import Self

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
ROOT = SCRIPTS.parent


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


alwaysdata = load("alwaysdata_deploy")


def test_render_setup_is_deleted() -> None:
    """The paused Render setup was removed entirely; alwaysdata is the only deploy path."""
    assert not (ROOT / ".github/workflows/deploy.yml").exists()
    assert not (SCRIPTS / "render_deploy.py").exists()
    assert not (SCRIPTS / "prune_ghcr.py").exists()


def test_prune_games_workflow() -> None:
    """Weekly 30-day retention over pinned SSH, applying only on schedule or confirmation."""
    workflow = (ROOT / ".github/workflows/prune-games.yml").read_text(encoding="utf-8")
    assert '- cron: "41 4 * * 1"' in workflow
    assert "workflow_dispatch:" in workflow
    assert "--days 30" in workflow
    assert "StrictHostKeyChecking=yes" in workflow
    assert "--backup" in workflow
    assert "flop7-prune-backup.db" in workflow
    assert "du -h ~/flop7/data/flop7.db" in workflow
    # The SSH shell does not inherit the site's DATABASE_URL; the script must
    # be pointed at the live DB on the host (\$HOME expands remotely).
    assert "DATABASE_URL=sqlite:////\\$HOME/flop7/data/flop7.db" in workflow


def test_alwaysdata_workflow_ref_guard_is_an_allowlist() -> None:
    """The ref guard must reject any character outside the allowlist, not just the first."""
    workflow = (ROOT / ".github/workflows/deploy-alwaysdata.yml").read_text(encoding="utf-8")
    assert "*[!A-Za-z0-9._/-]*" in workflow


def test_alwaysdata_basic_auth() -> None:
    header = alwaysdata.basic_auth("TOKEN", "gstavrooo")
    decoded = base64.b64decode(header.removeprefix("Basic ")).decode("utf-8")
    assert decoded == "TOKEN account=gstavrooo:"


def test_alwaysdata_find_site_by_address() -> None:
    sites = [
        {"id": 1, "type": "php", "addresses": ["other.alwaysdata.net"]},
        {"id": 2, "type": "user_program", "addresses": ["gstavrooo.alwaysdata.net"]},
    ]
    assert alwaysdata.find_site(sites, "gstavrooo.alwaysdata.net")["id"] == 2
    assert alwaysdata.find_site({"results": sites}, "https://gstavrooo.alwaysdata.net/")["id"] == 2
    assert alwaysdata.find_site(sites, "missing.alwaysdata.net") is None


def test_alwaysdata_check_site_rejects_wrong_config() -> None:
    alwaysdata.check_site({"type": "user_program", "signal_reload": None})
    with pytest.raises(alwaysdata.AlwaysDataError, match="site type"):
        alwaysdata.check_site({"type": "wsgi"})
    with pytest.raises(alwaysdata.AlwaysDataError, match="hot restart"):
        alwaysdata.check_site({"type": "user_program", "signal_reload": "SIGHUP"})


def test_alwaysdata_service_url_requires_https() -> None:
    assert alwaysdata.service_url("gstavrooo.alwaysdata.net") == "https://gstavrooo.alwaysdata.net"
    assert alwaysdata.service_url("https://gstavrooo.alwaysdata.net/") == "https://gstavrooo.alwaysdata.net"
    with pytest.raises(alwaysdata.AlwaysDataError, match="HTTPS"):
        alwaysdata.service_url("http://gstavrooo.alwaysdata.net")


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def test_alwaysdata_already_at_revision() -> None:
    url = "https://gstavrooo.alwaysdata.net"

    def opener_for(body: bytes):
        def opener(_url: str, *, timeout: float) -> FakeResponse:
            assert timeout == 10
            return FakeResponse(body)

        return opener

    assert alwaysdata.already_at_revision(url, "new", opener=opener_for(b'{"ok": true, "revision": "new"}'))
    assert not alwaysdata.already_at_revision(
        url, "new", opener=opener_for(b'{"ok": true, "revision": "old"}')
    )
    assert not alwaysdata.already_at_revision(
        url, "new", opener=opener_for(b'{"ok": false, "revision": "new"}')
    )
    assert not alwaysdata.already_at_revision(url, "new", opener=opener_for(b'{"ok": true}'))
    assert not alwaysdata.already_at_revision(url, "new", opener=opener_for(b"not json"))


def test_alwaysdata_already_at_revision_unreachable() -> None:
    def opener(_url: str, *, timeout: float) -> FakeResponse:
        raise OSError("unreachable")

    assert not alwaysdata.already_at_revision("https://gstavrooo.alwaysdata.net", "new", opener=opener)


def _deploy_env(monkeypatch, tmp_path: Path) -> Path:
    output = tmp_path / "github-output"
    monkeypatch.setenv("ALWAYS_DATA_API_KEY", "token")
    monkeypatch.setenv("ALWAYS_DATA_ACCOUNT", "gstavrooo")
    monkeypatch.setenv("EXPECTED_REVISION", "new")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("ALWAYS_DATA_ADDRESS", raising=False)
    monkeypatch.delenv("ALWAYS_DATA_API_BASE", raising=False)
    return output


def test_alwaysdata_main_skips_restart_when_already_at_revision(monkeypatch, tmp_path) -> None:
    output = _deploy_env(monkeypatch, tmp_path)
    calls: list[tuple[str, str]] = []

    def fake_api(method: str, path: str, token: str, account: str, body=None, *, base=None):
        calls.append((method, path))
        return [{"id": 2, "type": "user_program", "addresses": ["gstavrooo.alwaysdata.net"]}]

    def opener(_url: str, *, timeout: float) -> FakeResponse:
        return FakeResponse(b'{"ok": true, "revision": "new"}')

    alwaysdata.main(api=fake_api, opener=opener)
    assert calls == [("GET", "/site/")]
    assert output.read_text(encoding="utf-8") == "site_id=2\nservice_url=https://gstavrooo.alwaysdata.net\n"


def test_alwaysdata_main_restarts_when_revision_differs(monkeypatch, tmp_path) -> None:
    output = _deploy_env(monkeypatch, tmp_path)
    calls: list[tuple[str, str]] = []
    responses = [b'{"ok": true, "revision": "old"}', b'{"ok": true, "revision": "new"}']

    def fake_api(method: str, path: str, token: str, account: str, body=None, *, base=None):
        calls.append((method, path))
        if method == "GET":
            return [{"id": 2, "type": "user_program", "addresses": ["gstavrooo.alwaysdata.net"]}]
        return {}

    def opener(_url: str, *, timeout: float) -> FakeResponse:
        return FakeResponse(responses.pop(0))

    alwaysdata.main(api=fake_api, opener=opener)
    assert calls == [("GET", "/site/"), ("POST", "/site/2/restart/")]
    assert output.read_text(encoding="utf-8") == "site_id=2\nservice_url=https://gstavrooo.alwaysdata.net\n"


def test_alwaysdata_health_poll_accepts_only_the_expected_revision() -> None:
    """Old and missing revisions are rejected before the expected one is accepted."""
    responses = [
        b'{"ok": true, "revision": "old"}',
        b'{"ok": true}',
        b'{"ok": true, "revision": "new"}',
    ]
    calls: list[str] = []

    def opener(url: str, *, timeout: float) -> FakeResponse:
        assert timeout == 10
        calls.append(url)
        return FakeResponse(responses.pop(0))

    url = "https://gstavrooo.alwaysdata.net"
    alwaysdata.wait_for_health(
        url, expected_revision="new", max_polls=3, interval=1, sleep=lambda _: None, opener=opener
    )
    assert calls == [f"{url}/api/health"] * 3


def test_alwaysdata_health_probe_rejects_bad_json() -> None:
    url = "https://gstavrooo.alwaysdata.net"
    assert alwaysdata.probe_health(url, lambda _u, *, timeout: FakeResponse(b"not json")) is None


def test_alwaysdata_health_poll_times_out() -> None:
    def opener(_url: str, *, timeout: float) -> FakeResponse:
        return FakeResponse(b'{"ok": true, "revision": "old"}')

    with pytest.raises(alwaysdata.AlwaysDataError, match="did not become healthy"):
        alwaysdata.wait_for_health(
            "https://gstavrooo.alwaysdata.net",
            expected_revision="new",
            max_polls=2,
            interval=1,
            sleep=lambda _: None,
            opener=opener,
        )


def test_alwaysdata_api_call_classifies_transient_http_errors(monkeypatch) -> None:
    """A 503 is retryable; a 404 is a fatal configuration error."""

    def failing(code: int):
        def urlopen(_request, *, timeout: float):
            raise urllib.error.HTTPError(
                "https://api.alwaysdata.com/v1/site/",
                code,
                "error",
                {},
                io.BytesIO(b"detail"),
            )

        return urlopen

    monkeypatch.setattr(alwaysdata.urllib.request, "urlopen", failing(503))
    with pytest.raises(alwaysdata.TransientAlwaysDataError, match="HTTP 503"):
        alwaysdata.api_call("GET", "/site/", "token", "gstavrooo")

    monkeypatch.setattr(alwaysdata.urllib.request, "urlopen", failing(404))
    with pytest.raises(alwaysdata.AlwaysDataError, match="HTTP 404") as info:
        alwaysdata.api_call("GET", "/site/", "token", "gstavrooo")
    assert not isinstance(info.value, alwaysdata.TransientAlwaysDataError)


def test_alwaysdata_api_call_retries_network_errors(monkeypatch) -> None:
    def urlopen(_request, *, timeout: float):
        raise urllib.error.URLError("connection reset")

    monkeypatch.setattr(alwaysdata.urllib.request, "urlopen", urlopen)
    with pytest.raises(alwaysdata.TransientAlwaysDataError, match="connection reset"):
        alwaysdata.api_call("GET", "/site/", "token", "gstavrooo")


def test_with_retries_recovers_from_transient_errors() -> None:
    calls: list[int] = []
    slept: list[int] = []

    def flaky():
        calls.append(len(calls) + 1)
        if len(calls) < 3:
            raise alwaysdata.TransientAlwaysDataError("HTTP 503")
        return "ok"

    assert alwaysdata.with_retries(flaky, attempts=4, sleep=slept.append) == "ok"
    assert len(calls) == 3
    assert slept == [2, 5]


def test_with_retries_gives_up_after_attempts() -> None:
    def broken():
        raise alwaysdata.TransientAlwaysDataError("HTTP 503")

    with pytest.raises(alwaysdata.TransientAlwaysDataError, match="HTTP 503"):
        alwaysdata.with_retries(broken, attempts=3, delays=(0,), sleep=lambda _: None)


def test_with_retries_does_not_retry_fatal_errors() -> None:
    calls: list[int] = []

    def fatal():
        calls.append(1)
        raise alwaysdata.AlwaysDataError("HTTP 404")

    with pytest.raises(alwaysdata.AlwaysDataError, match="HTTP 404"):
        alwaysdata.with_retries(fatal, sleep=lambda _: None)
    assert calls == [1]


def test_alwaysdata_main_retries_a_transient_site_lookup(monkeypatch, tmp_path) -> None:
    output = _deploy_env(monkeypatch, tmp_path)
    calls: list[tuple[str, str]] = []

    def flaky_api(method: str, path: str, token: str, account: str, body=None, *, base=None):
        calls.append((method, path))
        if len(calls) == 1:
            raise alwaysdata.TransientAlwaysDataError("alwaysdata API GET /site/: HTTP 503")
        return [{"id": 2, "type": "user_program", "addresses": ["gstavrooo.alwaysdata.net"]}]

    def opener(_url: str, *, timeout: float) -> FakeResponse:
        return FakeResponse(b'{"ok": true, "revision": "new"}')

    alwaysdata.main(api=flaky_api, opener=opener, sleep=lambda _: None)
    assert calls == [("GET", "/site/"), ("GET", "/site/")]
    assert output.read_text(encoding="utf-8") == "site_id=2\nservice_url=https://gstavrooo.alwaysdata.net\n"


def test_alwaysdata_workflow_follows_main_automatically() -> None:
    """Every merge to main deploys; manual dispatch and daily catch-up remain."""
    workflow = (ROOT / ".github/workflows/deploy-alwaysdata.yml").read_text(encoding="utf-8")
    assert "branches: [main]" in workflow
    assert 'paths-ignore: ["**.md"]' in workflow
    assert '- cron: "23 5 * * *"' in workflow
    assert "workflow_dispatch:" in workflow
    assert "ref: ${{ inputs.ref || github.sha }}" in workflow
    assert "EXPECTED_REVISION: ${{ steps.revision.outputs.sha }}" in workflow
    assert "ALWAYS_DATA_API_KEY" in workflow


def test_alwaysdata_workflow_pins_the_ssh_host_key() -> None:
    """The deploy must never learn the host key from the network it is trusting."""
    workflow = (ROOT / ".github/workflows/deploy-alwaysdata.yml").read_text(encoding="utf-8")
    assert "ssh-keyscan" not in workflow
    assert "StrictHostKeyChecking=yes" in workflow
    assert "ALWAYS_DATA_KNOWN_HOSTS" in workflow
    assert "refusing to trust a live scan" in workflow
