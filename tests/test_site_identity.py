"""Tests for recognising official addresses and imitations. Nothing is contacted."""
import pytest

from services.brands import BRANDS, FREE_HOSTING, PUBLIC_PAGE_HOSTS
from services.site_identity import identify, shared_host


@pytest.mark.parametrize("url, name", [
    ("https://www.leumi.co.il/he/login", "בנק לאומי"),
    ("https://mypost.israelpost.co.il/", "דואר ישראל"),
    ("https://www.gov.il/he", "ממשלת ישראל"),
    ("https://www.btl.gov.il/", "ביטוח לאומי"),
])
def test_official_address(url, name):
    identity = identify([url])
    assert identity.official_name == name
    assert identity.imitates is None


@pytest.mark.parametrize("urls", [
    ["https://leumi.co.il.evil.xyz/"],
    ["https://notleumi.co.il/"],
    ["https://leumi.co.il@evil.xyz/"],
    ["https://user@leumi.co.il/"],
    ["https://leumi.co.il:8443/"],
    ["https://sites.google.com/view/leumi"],  # anyone can publish here
    ["https://www.facebook.com/some-page"],
    ["https://bit.ly/x", "https://www.leumi.co.il/"],
    ["https://www.leumi.co.il/", "https://evil.xyz/"],
    ["https://www.paypal.com/", "https://www.leumi.co.il/"],
    [],
])
def test_not_called_official(urls):
    assert identify(urls).official_name is None


@pytest.mark.parametrize("url, name, disguised", [
    ("https://israel-post-pay.xyz/", "דואר ישראל", False),
    ("https://leumi-login.com/", "בנק לאומי", False),
    ("https://paypal.com.evil.xyz/", "PayPal", False),
    ("https://leumi.co.il.evil.xyz/", "בנק לאומי", False),
    ("https://www.roblox.com.pt/users/1", "Roblox", False),
    ("https://faccebook.com.vn/", "Facebook", True),
    ("https://paypa1.com/", "PayPal", True),
    ("https://www.1nstagram.vercel.app/", "Instagram", True),
    ("https://xn--pypal-4ve.com/", "PayPal", True),  # Cyrillic a
    ("https://instagramlogin08.blogspot.com/", "Instagram", False),
    ("https://bit-pay-confirm.xyz/", "ביט", False),
    ("https://leumibank.com/", "בנק לאומי", False),
    ("https://secureleumi.com/", "בנק לאומי", False),
    ("https://b00king-confirm.com/", "Booking", True),
    ("https://app1e-verify.com/", "Apple", True),
    ("https://s.co/a", None, False),
])
def test_imitation(url, name, disguised):
    identity = identify([url])
    assert (identity.imitates, identity.disguised) == (name, disguised)


@pytest.mark.parametrize("url", [
    "https://finance.yahoo.com/", "https://www.hotels.com/", "https://www.maxfashion.com/",
    "https://www.wisecleaner.com/", "https://www.orbit.com/", "https://partner.example.com/",
    "https://www.amazon.fr/", "https://www.google.de/", "https://outlook.mycompany.co.il/",
    "https://www.ynet.co.il/article/facebook-login-tips", "https://www.appleinsider.com/",
])
def test_ordinary_sites_are_not_imitations(url):
    assert identify([url]).imitates is None


def test_imitation_in_any_hop_is_found():
    assert identify(["https://leumi-login.com/", "https://evil.xyz/"]).imitates == "בנק לאומי"


@pytest.mark.parametrize("host, service", [
    ("a.pages.dev", "pages.dev"), ("a.weebly.com", "weebly.com"), ("sites.google.com", "sites.google.com"),
    ("www.weebly.com", None), ("weebly.com", None), ("www.ynet.co.il", None),
])
def test_shared_host(host, service):
    assert shared_host(host) == service


@pytest.mark.parametrize("url, random_name", [
    ("https://kavdoro-zermari-dazvani.pages.dev/", True),
    ("https://check-multi-99345.pages.dev/", True),
    ("https://github-readme-stats.vercel.app/", False),
    ("https://kavdoro-zermari-dazvani.com/", False),
])
def test_random_name(url, random_name):
    assert identify([url]).random_name is random_name


@pytest.mark.parametrize("url, brand", [
    ("https://sites.google.com/view/leumi-login-verify", "בנק לאומי"),
    ("https://docs.google.com/forms/d/e/paypal-verify/viewform", "PayPal"),
    ("https://sites.google.com/view/google-tips", None),
])
def test_page_name_on_a_known_company_public_host(url, brand):
    assert identify([url]).mentions == brand


def test_fake_appeal_page_on_shared_hosting():
    assert identify(["https://some-name.pages.dev/help/contact/1/appeals"]).lure_words == ["appeals"]
    assert identify(["https://example.com/help/appeals"]).lure_words == []


@pytest.mark.parametrize("url", ["https://[bad/", "https://xn--a.com/", "http://185.22.1.9/", "", "https://leumi.co.il:99999/"])
def test_odd_links_do_not_crash(url):
    assert identify([url]).official_name is None


def test_brand_list_is_consistent():
    domains = [d for brand in BRANDS for d in brand.domains]
    assert len(domains) == len(set(domains))
    assert all(d == d.lower() and "/" not in d for d in domains)
    for brand in BRANDS:
        if not brand.user_content:
            assert not any(d in FREE_HOSTING + PUBLIC_PAGE_HOSTS for d in brand.domains), brand.name
