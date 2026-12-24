"""Can anyone but our own jobs read, list or write the private price stores? (25 Dec 2026, docs/design/private_files.md)
prepare: puts a harmless test file in the research store (service key). try: as a visitor and as an ordinary member, asks
for it and for the shares' list in every way the storage service offers. Any success fails the run. Prints no contents."""
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
TARGETS = {"research": "lists/locked_test.json", "prices": "daily/equity.json"}


def call(path, headers, data=None, method=None):
    req = urllib.request.Request(os.environ["SUPABASE_URL"].rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def prepare():
    spec = importlib.util.spec_from_file_location("job_files", os.path.join(here, "private_files.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.private_bucket()
    m.keep_list(TARGETS["research"], {"test": "nothing here"})
    print("Test file saved")


def attempts(who, headers):
    bad = []
    for bucket, name in TARGETS.items():
        for label, path in (("signed-in address", f"/storage/v1/object/authenticated/{bucket}/{name}"),
                            ("plain address", f"/storage/v1/object/{bucket}/{name}"), ("public address", f"/storage/v1/object/public/{bucket}/{name}")):
            if call(path, headers)[0] < 400:
                bad.append(f"{who} read {bucket} by its {label}")
        js = {**headers, "Content-Type": "application/json"}
        code, body = call(f"/storage/v1/object/sign/{bucket}/{name}", js, json.dumps({"expiresIn": 60}).encode(), "POST")
        if code < 400:
            bad.append(f"{who} got a link into {bucket}")
        code, body = call(f"/storage/v1/object/list/{bucket}", js, json.dumps({"prefix": name.split("/")[0], "limit": 10}).encode(), "POST")
        if code < 400 and json.loads(body):
            bad.append(f"{who} listed {bucket}")
        code, _ = call(f"/storage/v1/object/{bucket}/written_by_{who}.txt", {**headers, "Content-Type": "text/plain"}, b"x", "POST")
        if code < 400:
            bad.append(f"{who} wrote to {bucket}")
    print(f"{who}: {'every try refused' if not bad else 'GOT IN'}")
    return bad


def main():
    if sys.argv[1:] == ["prepare"]:
        return prepare()
    key = os.environ["SUPABASE_ANON_KEY"]
    code, body = call("/auth/v1/token?grant_type=password", {"apikey": key, "Content-Type": "application/json"},
                      json.dumps({"email": os.environ["DEMO_EMAIL"], "password": os.environ["DEMO_PASSWORD"]}).encode(), "POST")
    if code != 200:
        sys.exit(f"The test member could not sign in (HTTP {code}): nothing proved")
    member = json.loads(body)["access_token"]
    # the member can use storage at all: otherwise "refused" would prove nothing
    code, _ = call("/storage/v1/bucket", {"apikey": key, "Authorization": f"Bearer {member}"})
    if code >= 500:
        sys.exit("The storage service isn't answering: nothing proved")
    bad = attempts("visitor", {"apikey": key, "Authorization": f"Bearer {key}"}) + attempts("member", {"apikey": key, "Authorization": f"Bearer {member}"})
    if bad:
        sys.exit("NOT PRIVATE: " + "; ".join(bad))


if __name__ == "__main__":
    main()
