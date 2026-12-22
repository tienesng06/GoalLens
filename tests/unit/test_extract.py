import pytest

from goallens.extract import ExtractError, download, matches_to_fetch

SHA = "a" * 40


def test_matches_to_fetch_selects_new_and_changed_matches():
    records = [{"match_id": 1, "v": 1}, {"match_id": 2, "v": 1}, {"match_id": 3, "v": 2}]
    loaded = {1: {"match_id": 1, "v": 1}, 3: {"match_id": 3, "v": 1}}
    assert matches_to_fetch(records, loaded) == [2, 3]
    assert matches_to_fetch(records, loaded, full=True) == [1, 2, 3]
    assert matches_to_fetch(records, {r["match_id"]: r for r in records}) == []


@pytest.fixture
def served(fake_source, tmp_path):
    (tmp_path / SHA / "data").mkdir(parents=True)
    (tmp_path / SHA / "data" / "f.json").write_text('{"ok": true}')
    fake_source.roots[SHA] = tmp_path / SHA / "data"
    return fake_source, f"{fake_source.url}/{SHA}/data/f.json", f"/{SHA}/data/f.json"


def test_download_retries_server_errors_then_succeeds(served, tmp_path):
    source, url, path = served
    source.failures[path] = [503, 503]
    assert download(url, tmp_path / "out" / "f.json", backoff=0) == len('{"ok": true}')
    assert source.requests[path] == 3
    assert (tmp_path / "out" / "f.json").read_text() == '{"ok": true}'


def test_download_retries_a_connection_closed_before_the_end(served, tmp_path):
    source, url, path = served
    source.failures[path] = ["short"]
    download(url, tmp_path / "f.json", backoff=0)
    assert source.requests[path] == 2
    assert (tmp_path / "f.json").read_text() == '{"ok": true}'


def test_truncated_body_never_lands_under_the_real_name(served, tmp_path):
    source, url, path = served
    source.failures[path] = ["short"] * 3
    with pytest.raises(ExtractError, match="after 3 attempts"):
        download(url, tmp_path / "f.json", retries=3, backoff=0)
    assert not (tmp_path / "f.json").exists()


def test_not_found_is_not_retried(served, tmp_path):
    source, url, _ = served
    missing = url.replace("f.json", "missing.json")
    with pytest.raises(ExtractError, match="HTTP 404"):
        download(missing, tmp_path / "missing.json", backoff=0)
    assert source.requests[f"/{SHA}/data/missing.json"] == 1


def test_connection_refused_is_retried_then_reported(tmp_path):
    with pytest.raises(ExtractError, match=r"127\.0\.0\.1:9/x\.json failed after 2 attempts"):
        download("http://127.0.0.1:9/x.json", tmp_path / "x.json", retries=2, backoff=0)
