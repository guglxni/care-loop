"""The website served beside the API: what is public, and what waits for the passcode."""

import pytest
from werkzeug.test import Client

from app.website import Website
from tests.helpers import assert_error
from tests.test_demo_access import ACCESS, PASSCODE, PROFILE, shared  # noqa: F401

HOST = "https://demo.example"
PROPOSAL = "/assets/ProposalPage-abc123.js"


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "secret.txt").write_text("outside")
    (tmp_path / "dist" / "index.html").write_text("the page")
    (tmp_path / "dist" / "assets" / "index-abc123.js").write_text("app")
    (tmp_path / "dist" / PROPOSAL.lstrip("/")).write_text("proposal")
    return tmp_path / "dist"


@pytest.fixture
def browser(shared, folder):  # noqa: F811
    return Client(Website(shared, folder))


def test_pages_and_files_are_public(browser):
    for path in ("/", "/care-team", "/for-curafamily", "/index.html"):
        response = browser.get(path, base_url=HOST)
        assert (response.status_code, response.text) == (200, "the page"), path
        assert response.headers["Cache-Control"] == "no-cache"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "noindex" in response.headers["X-Robots-Tag"]
    response = browser.get("/assets/index-abc123.js", base_url=HOST)
    assert "immutable" in response.headers["Cache-Control"]


def test_the_api_keeps_its_own_rules(browser):
    assert_error(browser.get(PROFILE, base_url=HOST), 401, "unauthorized")
    assert_error(browser.get("/api/v1/none", base_url=HOST), 401, "unauthorized")


def test_the_proposal_waits_for_the_passcode(browser):
    for path in (PROPOSAL, PROPOSAL.replace("Page", "%50age")):
        response = browser.get(path, base_url=HOST)
        assert response.status_code == 404 and "proposal" not in response.text, path
    assert browser.post(ACCESS, base_url=HOST, json={"passcode": PASSCODE}).status_code == 200
    response = browser.get(PROPOSAL, base_url=HOST)
    assert (response.status_code, response.text) == (200, "proposal")
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "path",
    ["/assets/./ProposalPage-abc123.js", "/x/../assets/ProposalPage-abc123.js", "/assets//ProposalPage-abc123.js", "//assets/ProposalPage-abc123.js",
     "/./assets/ProposalPage-abc123.js", "/assets/proposalpage-abc123.js", "/ASSETS/ProposalPage-abc123.js"],
)
def test_another_spelling_does_not_open_the_proposal(browser, path):
    assert "proposal" not in browser.get(path, base_url=HOST).text


@pytest.mark.parametrize("path", ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt", "//secret.txt"])
def test_files_outside_the_build_are_never_sent(browser, path):
    assert "outside" not in browser.get(path, base_url=HOST).text


def test_a_missing_file_and_a_write_are_refused(browser):
    assert browser.get("/assets/none.js", base_url=HOST).status_code == 404
    assert browser.post("/", base_url=HOST).status_code == 405


def test_an_unbuilt_website_does_not_start(app, tmp_path):
    with pytest.raises(RuntimeError, match="not built"):
        Website(app, tmp_path)
