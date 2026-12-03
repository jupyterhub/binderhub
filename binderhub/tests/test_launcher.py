"""Test launcher"""

from types import SimpleNamespace

import pytest
from tornado import web

from binderhub.launcher import Launcher


async def my_pre_launch_hook(launcher, *args):
    raise web.HTTPError(
        400, "Launch is not possible with parameters: " + ",".join(args)
    )


async def test_pre_launch_hook():
    launcher = Launcher(create_user=False, pre_launch_hook=my_pre_launch_hook)
    parameters = ["image", "test_user", "test_server", "repo_url"]
    with pytest.raises(web.HTTPError) as excinfo:
        _ = await launcher.launch(*parameters)
    assert excinfo.value.status_code == 400
    message = excinfo.value.log_message
    assert parameters == message.split(":", 1)[-1].lstrip().split(",")


async def test_stopped_named_server_counts_towards_limit(monkeypatch):
    launcher = Launcher(
        create_user=False,
        allow_named_servers=True,
        named_server_limit_per_user=2,
        pre_launch_hook=my_pre_launch_hook,
    )

    async def api_request(url, method):
        assert method == "GET"
        if url == "users/test_user":
            return SimpleNamespace(body=b'{"servers": {"running": {"ready": true}}}')
        assert url == "users/test_user?include_stopped_servers=1"
        return SimpleNamespace(
            body=b'{"servers": {"running": {"ready": true}, "stopped": {"ready": false}}}'
        )

    monkeypatch.setattr(launcher, "api_request", api_request)
    with pytest.raises(web.HTTPError, match="maximum of 2 named servers") as excinfo:
        await launcher.launch("image", "test_user", "new", "repo_url")
    assert excinfo.value.status_code == 409
