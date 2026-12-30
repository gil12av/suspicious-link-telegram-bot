"""The benchmark must never contact a phishing site."""
import socket
from unittest.mock import patch

import pytest
import requests

from benchmark.guard import ContactBlocked, whois_only
from benchmark.run import analyze_phishing, load_legit
from core.schemas import Verdict
from services.link_checker import check_ssl_valid
from services.url_utils import resolve_url


@pytest.mark.parametrize("contact", [
    lambda: requests.get("https://phish.example/"),
    lambda: requests.get("http://203.0.113.9/"),
    lambda: socket.getaddrinfo("phish.example", 443),
    lambda: socket.gethostbyname("phish.example"),
    lambda: socket.gethostbyaddr("203.0.113.9"),
    lambda: socket.create_connection(("phish.example", 80)),
    lambda: socket.socket().connect(("phish.example", 443)),
    lambda: socket.socket().connect_ex(("phish.example", 443)),
])
def test_every_kind_of_contact_is_refused(contact):
    attempts = []
    with whois_only(attempts), pytest.raises((ContactBlocked, requests.ConnectionError)):
        contact()
    assert attempts


def test_bot_code_cannot_reach_a_site_inside_the_guard():
    attempts = []
    with whois_only(attempts):
        assert resolve_url("https://phish.example/").num_redirects is None
        assert check_ssl_valid("phish.example") is None
    assert len(attempts) >= 3


def test_whois_is_allowed_and_everything_is_restored():
    before = (socket.socket.connect, socket.getaddrinfo)
    called = []
    with patch.object(socket.socket, "connect", lambda self, address: called.append(address)):
        with whois_only([]):
            socket.socket().connect(("whois.example", 43))
    assert called == [("whois.example", 43)]
    assert (socket.socket.connect, socket.getaddrinfo) == before


def test_phishing_run_makes_no_contact():
    with patch("services.link_checker._lookup_whois_record", side_effect=OSError()):
        results, blocked = analyze_phishing(["https://phish.example/a", "http://203.0.113.9/b"], 2)
    assert blocked == 0
    assert [r.verdict for r in results] == [Verdict.INCOMPLETE, Verdict.SUSPICIOUS]


def test_legit_list_is_large_and_has_no_duplicates():
    lines = [l for l in open("benchmark/legit.txt", encoding="utf-8") if l.startswith("http")]
    assert len(lines) == len(load_legit()) >= 180
