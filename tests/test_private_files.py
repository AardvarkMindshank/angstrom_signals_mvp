"""25 Dec 2026: raw price files live in a private store; our jobs get ten-minute links with GitHub's identity token."""
import importlib.util
import json
import subprocess
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
jwt = pytest.importorskip("jwt")
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import private_files as pf  # noqa: E402
import service.app as svc  # noqa: E402
from service import research_files as rf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
GOOD = {"iss": rf.ISSUER, "aud": rf.AUDIENCE, "repository_id": rf.REPOSITORY_ID, "ref": "refs/heads/main",
        "event_name": "workflow_dispatch",
        "job_workflow_ref": "AardvarkMindshank/angstrom_signals_mvp/.github/workflows/set-studies.yml@refs/heads/main"}


def token(key=KEY, alg="RS256", **change):
    now = int(time.time())
    return jwt.encode({**GOOD, "iat": now, "exp": now + 300, **change}, key, algorithm=alg)


def test_only_our_own_jobs_are_let_in():
    pub = KEY.public_key()
    assert rf.job(token(), pub) == "set-studies"
    other = "AardvarkMindshank/angstrom_signals_mvp/.github/workflows/{}@{}"
    bad = [dict(repository_id="1"), dict(aud="sts.amazonaws.com"), dict(iss="https://evil.example"), dict(exp=1),
           dict(ref="refs/heads/feature"), dict(ref="refs/pull/3/merge"), dict(event_name="pull_request"),
           dict(event_name="pull_request_target"), dict(job_workflow_ref=other.format("app-shots.yml", "refs/heads/main")),
           dict(job_workflow_ref=other.format("set-studies.yml", "refs/heads/feature")), dict(job_workflow_ref=None),
           dict(job_workflow_ref="evil/repo/.github/workflows/set-studies.yml@refs/heads/main")]
    for change in bad:
        with pytest.raises(rf.Refused):
            rf.job(token(**change), pub)
    assert rf.job(token(iat=int(time.time()) + 5), pub) == "set-studies"                     # clocks a little apart
    stranger = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for t in ("", "x", "a.b.c", token(stranger), token("a-shared-secret-that-is-long-enough", "HS256"), "x" * 9000):
        with pytest.raises(rf.Refused):
            rf.job(t, pub)


class Storage:
    """The storage service: kept by path, as the REST address and as the client see it."""
    def __init__(self, public=False):
        self.files, self.bucket = {}, {"public": public}

    def from_(self, name):
        assert name == pf.BUCKET
        return self

    def download(self, path):
        return self.files[path]

    def create_signed_urls(self, paths, seconds):
        assert seconds == 600
        return [{"path": p, "signedURL": f"https://x/{p}", "error": None if p in self.files else "Not found"} for p in paths]


@pytest.fixture
def script(monkeypatch):
    spec = importlib.util.spec_from_file_location("job_files_test", ROOT / ".github/scripts/private_files.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    store = Storage()

    def storage(path, data=None, method="GET", kind="", upsert=False, **kw):
        if path == f"bucket/{pf.BUCKET}":
            return json.dumps(store.bucket).encode()
        name = m.urllib.parse.unquote(path.removeprefix(f"object/{pf.BUCKET}/"))
        if method == "GET":
            if name not in store.files:
                raise m.Missing("not found")
            return store.files[name]
        store.files[name] = data
    monkeypatch.setattr(m, "storage", storage)
    return m, store


def test_saved_files_come_back_the_same_and_an_earlier_set_is_never_served(script, tmp_path, monkeypatch, capsys):
    m, store = script
    m.put({"data/prices/^IRX.csv.gz": b"one", "data/prices/GONE.csv.gz": b"old"}, "data/prices", version="abc")
    db = type("DB", (), {"storage": store})()
    with pytest.raises(KeyError):                          # a copy that stopped here serves nothing
        rf.links(db, ["data/prices"])
    m.put({"data/prices/^IRX.csv.gz": b"new", "data/prices/BTC-USD.csv.gz": b"two", "data/prices/SAME.csv.gz": b"two"}, "data/prices")
    assert not any("^" in k for k in store.files)          # the storage service refuses ^ in a name
    assert set(json.loads(store.files["lists/data__prices/abc.json"])) == {"data/prices/^IRX.csv.gz", "data/prices/GONE.csv.gz"}
    files = rf.links(db, ["data/prices"])
    assert {f["path"] for f in files} == {"data/prices/^IRX.csv.gz", "data/prices/BTC-USD.csv.gz", "data/prices/SAME.csv.gz"}
    assert [f["path"] for f in rf.links(db, ["data/prices/BTC-USD.csv.gz"])] == ["data/prices/BTC-USD.csv.gz"]
    for bad in ("data/derivatives", "../x", "/etc/passwd", "data/prices/../../x", "data/prices/none.gz", ""):
        with pytest.raises(LookupError):
            rf.links(db, [bad])
    monkeypatch.setattr(m, "identity", lambda: "t")
    monkeypatch.setattr(m, "ask", lambda url, data=None, **k: json.dumps({"files": files}).encode() if url == m.SERVICE
                        else store.files[url.removeprefix("https://x/")])
    m.get(tmp_path, ["data/prices"])
    assert (tmp_path / "data/prices/^IRX.csv.gz").read_bytes() == b"new"
    out = capsys.readouterr().out
    assert "https" not in out
    store.files[pf.object_path("data/prices/BTC-USD.csv.gz", pf.blob_id(b"two"))] = b"twx"
    with pytest.raises(RuntimeError, match="not the file that was saved"):
        m.get(tmp_path, ["data/prices"])


def test_a_public_store_is_refused(script):
    m, store = script
    store.bucket["public"] = True
    with pytest.raises(RuntimeError, match="not private"):
        m.put({"data/prices/a.gz": b"x"}, "data/prices")
    assert not store.files


def test_the_id_is_gits_own(tmp_path):
    (tmp_path / "f").write_bytes(b"\x1f\x8bprices\n")
    assert subprocess.run(["git", "hash-object", str(tmp_path / "f")], capture_output=True, text=True).stdout.strip() == pf.blob_id(b"\x1f\x8bprices\n")


def test_the_address(monkeypatch, script):
    m, store = script
    m.put({"data/prices/a.gz": b"x"}, "data/prices")
    c = TestClient(svc.app)
    assert c.post("/jobs/research-files", json={"paths": ["data/prices"]}).status_code == 403
    monkeypatch.setattr(rf, "_signing_key", lambda _t: KEY.public_key())
    monkeypatch.setattr(rf, "database", lambda: type("DB", (), {"storage": store})())
    h = {"Authorization": f"Bearer {token()}"}
    got = c.post("/jobs/research-files", json={"paths": ["data/prices"]}, headers=h)
    assert got.status_code == 200 and got.json()["files"][0]["size"] == 1
    assert c.post("/jobs/research-files", json={"paths": ["data/none"]}, headers=h).status_code == 404
    assert c.post("/jobs/research-files", json={"paths": []}, headers=h).status_code == 422


def test_made_up_tokens_cannot_tie_up_the_service(monkeypatch):
    asked = []

    class Down:
        def get_signing_key_from_jwt(self, _t):
            asked.append(1)
            raise jwt.PyJWKClientConnectionError("down")
    monkeypatch.setattr(rf, "_keys", Down())
    monkeypatch.setattr(rf, "_failed_at", -1e9)
    c = TestClient(svc.app)
    codes = {c.post("/jobs/research-files", json={"paths": ["data/prices"]}, headers={"Authorization": f"Bearer {token()}"}).status_code
             for _ in range(20)}
    assert len(asked) == 1 and codes <= {403, 503}


def test_only_a_plain_not_found_reads_as_an_empty_list(monkeypatch):
    """A passing error once read as "no list" would lose the list."""
    import io
    import urllib.error
    spec = importlib.util.spec_from_file_location("job_files_test2", ROOT / ".github/scripts/private_files.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setenv("SUPABASE_URL", "https://x"); monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    monkeypatch.setattr(m.time, "sleep", lambda _s: None)

    def answer(code, body):
        def go(*_a, **_k):
            raise urllib.error.HTTPError("https://secret", code, "x", {}, io.BytesIO(body))
        monkeypatch.setattr(m.urllib.request, "urlopen", go)
    answer(400, b'{"statusCode":"404","error":"not_found","message":"Object not found"}')
    assert m.listed("lists/x.json") == {}
    for code, body in ((400, b'{"statusCode":"400","error":"InvalidKey"}'), (400, b""), (500, b""), (403, b"")):
        answer(code, body)
        with pytest.raises(RuntimeError) as e:
            m.listed("lists/x.json")
        assert "secret" not in str(e.value)
