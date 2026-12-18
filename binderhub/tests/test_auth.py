"""Test authentication"""

import ipaddress
import json
from unittest import mock
from urllib.parse import urlparse

import pytest

from .conftest import skip_remote
from .utils import async_requests


@pytest.fixture
def use_session():
    # setup
    async_requests.set_session()
    yield "run the test function"
    # teardown
    async_requests.delete_session()


@pytest.mark.parametrize(
    "app,path,authenticated",
    [
        ("app_with_auth_config", "/", True),  # main page
        (
            True,
            "/v2/gh/binderhub-ci-repos/requirements/d687a7f9e6946ab01ef2baa7bd6d5b73c6e904fd",
            True,
        ),
        ("app_with_auth_config", "/metrics", False),
    ],
    indirect=[
        "app"
    ],  # send param "app_with_auth_config" to app fixture, so that it loads authentication configuration
)
@pytest.mark.auth
async def test_auth(app, path, authenticated, use_session):
    url = f"{app.url}{path}"
    r = await async_requests.get(url)
    assert r.status_code == 200, f"{r.status_code} {url}"
    if not authenticated:
        # not authenticated, we should get the page and be done
        assert r.url == url
        return
    assert "/hub/login" in urlparse(r.url).path

    # acquire a _xsrf cookie to pass in the post request we are about to make
    # hub_url should already end in /
    login_url = f"{app.hub_url}hub/login"
    r2 = await async_requests.get(login_url)
    assert r2.status_code == 200, f"{r2.status_code} {r2.url}"
    _xsrf_cookie = r2.cookies.get("_xsrf", path="/hub/")
    assert _xsrf_cookie

    # submit login form
    r3 = await async_requests.post(
        r.url, data={"username": "dummy", "password": "dummy", "_xsrf": _xsrf_cookie}
    )
    assert r3.status_code == 200, f"{r3.status_code} {r3.url}"
    # verify that we landed at the destination after auth
    assert r3.url == url


@skip_remote
@pytest.mark.parametrize("ban_method", ["ban_networks", "check_request_ban"])
@pytest.mark.parametrize(
    "path, banned, prefixlen, status",
    [
        ("/", True, 32, 403),
        ("/", False, 32, 200),
        (
            "/v2/gh/binderhub-ci-repos/requirements/d687a7f9e6946ab01ef2baa7bd6d5b73c6e904fd",
            True,
            24,
            403,
        ),
        (
            "/build/gh/binderhub-ci-repos/requirements/d687a7f9e6946ab01ef2baa7bd6d5b73c6e904fd",
            True,
            24,
            403,
        ),
        # ban checks shouldn't affect health endpoint
        ("/health", True, 32, (200, 503)),
        ("/health", False, 24, (200, 503)),
    ],
)
async def test_ban_networks(
    request, app, use_session, ban_method, path, banned, prefixlen, status
):
    url = f"{app.url}{path}"

    local_net = [
        str(ipaddress.ip_network("127.0.0.1").supernet(new_prefix=prefixlen)),
        str(ipaddress.ip_network("::1").supernet(new_prefix=prefixlen)),
    ]

    if ban_method == "ban_networks":
        ban_networks = {
            "255.255.255.255/32": "255.x",
            "1.0.0.0/8": "1.x",
        }
        if banned:
            for net in local_net:
                ban_networks[net] = "local"
        check_request_ban = None
        ban_message = "Requests from local are not allowed"
    else:
        # To test check_request_ban we disable ban_networks and
        # reimplement it using a custom callable
        ban_networks = {}

        async def check_request_ban_callable(*, ip, **kwargs):
            ipaddr = ipaddress.ip_address(ip)
            if ipaddr in ipaddress.ip_network("255.255.255.255/32"):
                return "255.x"
            if ipaddr in ipaddress.ip_network("1.0.0.0/8"):
                return "1.x"
            if banned:
                for net in local_net:
                    if ipaddr in ipaddress.ip_network(net):
                        return "local"

        check_request_ban = check_request_ban_callable
        ban_message = "Request not allowed"

    # pass through trait validators on app
    app.ban_networks = ban_networks
    app.check_request_ban = check_request_ban

    def reset():
        app.ban_networks = {}
        app.check_request_ban = None

    request.addfinalizer(reset)
    with mock.patch.dict(
        app.tornado_app.settings,
        {
            "ban_networks": app.ban_networks,
            "check_request_ban": app.check_request_ban,
        },
    ):
        r = await async_requests.get(url)
    if isinstance(status, int):
        assert r.status_code == status
    else:
        # allow container of statuses
        assert r.status_code in status

    if status == 403:
        # check error message on 403
        assert ban_message in r.text
        if ban_method != "ban_networks":
            assert "local" not in r.text

    if banned and path.startswith("/build"):
        # /build/ is event-stream, so allow connecting with status 200
        # and a failure message
        assert r.headers["content-type"] == "text/event-stream"
        assert ban_message in r.text
        events = []
        for line in r.text.splitlines():
            if line.startswith("data:"):
                _, json_event = line.split(":", 1)
                events.append(json.loads(json_event))
        event = events[-1]
        assert event["phase"] == "failed"
        assert event["status_code"] == 403
        assert ban_message in event["message"]


@skip_remote
@pytest.mark.parametrize(
    "network_banned, callable_banned, status",
    [
        (False, False, 200),
        (True, False, 403),
        (False, True, 403),
        (True, True, 403),
    ],
)
async def test_ban_networks_and_check_request_ban(
    request, app, use_session, network_banned, callable_banned, status
):
    url = f"{app.url}/"
    ban_networks = {}
    if network_banned:
        ban_networks = {
            "127.0.0.1/32": "local",
            "::1/128": "local",
        }

    async def check_request_ban(*, ip, **kwargs):
        if callable_banned:
            return "callable banned"
        return None

    app.ban_networks = ban_networks
    app.check_request_ban = check_request_ban

    def reset():
        app.ban_networks = {}
        app.check_request_ban = None

    request.addfinalizer(reset)
    with mock.patch.dict(
        app.tornado_app.settings,
        {
            "ban_networks": app.ban_networks,
            "check_request_ban": app.check_request_ban,
        },
    ):
        r = await async_requests.get(url)
    assert r.status_code == status
    if status == 403 and not network_banned:
        assert "Request not allowed" in r.text
        assert "callable banned" not in r.text
