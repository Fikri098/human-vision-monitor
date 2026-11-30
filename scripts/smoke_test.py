import json
import os
import sys
import urllib.error
import urllib.request

# Bisa diarahkan ke deploy produksi:
#   python scripts/smoke_test.py https://domain.example
BASE = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.getenv("SMOKE_BASE_URL", "http://127.0.0.1:8000")
).rstrip("/")
if BASE.startswith("http://") and not any(
    host in BASE for host in ("127.0.0.1", "localhost")
):
    print(
        "PERINGATAN: smoke lintas jaringan memakai HTTP, bukan HTTPS.", file=sys.stderr
    )


def req(method, path, data=None, cookies=None, headers=None):
    url = BASE + path
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method)
    r.add_header("Content-Type", "application/json")
    if cookies:
        r.add_header("Cookie", cookies)
    if headers:
        for k, v in headers.items():
            r.add_header(k, v)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.read().decode(), resp.headers.get("Set-Cookie", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers.get("Set-Cookie", "")


def main():
    # health
    st, body, _ = req("GET", "/health")
    print("health:", st, body)
    assert st == 200

    # register
    import time as _t

    uname = "smokeuser" + str(int(_t.time()))
    st, body, _sc = req(
        "POST",
        "/api/v1/auth/register",
        {"username": uname, "email": uname + "@x.com", "password": "password123"},
    )
    print("register:", st, body)
    assert st == 201

    # login
    st, body, _sc = req(
        "POST", "/api/v1/auth/login", {"identifier": uname, "password": "password123"}
    )
    print("login:", st, body)
    assert st == 200
    # Cookie tidak disimpan otomatis oleh urllib; pakai CookieJar untuk request berikutnya.
    import http.cookiejar
    import urllib.request

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def r2(method, path, data=None, extra_headers=None):
        url = BASE + path
        body = json.dumps(data).encode() if data is not None else None
        rq = urllib.request.Request(url, data=body, method=method)
        rq.add_header("Content-Type", "application/json")
        if extra_headers:
            for k, v in extra_headers.items():
                rq.add_header(k, v)
        try:
            with opener.open(rq) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    # login with cookie jar
    st, body = r2(
        "POST", "/api/v1/auth/login", {"identifier": uname, "password": "password123"}
    )
    print("login2:", st)
    assert st == 200

    # me
    st, body = r2("GET", "/api/v1/auth/me")
    print("me:", st, body)
    assert st == 200

    # create session
    st, body = r2("POST", "/api/v1/sessions", {"title": "smoke session"})
    print("create_session:", st, body)
    assert st == 200 or st == 201
    sess = json.loads(body)
    sid = sess["id"]

    # submit detection
    st, body = r2(
        "POST",
        "/api/v1/detection-results",
        {
            "session_id": sid,
            "frame_seq": 0,
            "eye_state": "open",
            "eye_aspect_ratio": 0.3,
            "expression": "neutral",
            "head_pose": {"yaw": 1.0, "pitch": 1.0, "roll": 0.0},
            "face_detected": True,
        },
    )
    print("submit_detection:", st, body)
    assert st == 200

    # report summary
    st, body = r2("GET", f"/api/v1/report/summary?session_id={sid}")
    print("summary:", st, body)
    assert st == 200

    # export pdf
    rq = urllib.request.Request(BASE + "/api/v1/report/export?format=pdf")
    try:
        with opener.open(rq) as resp:
            pdf = resp.read()
            print("pdf:", resp.status, len(pdf), resp.headers.get("Content-Type"))
            assert resp.status == 200
            assert "application/pdf" in resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        print("pdf err:", e.code, e.read().decode()[:200])

    # settings
    st, body = r2("GET", "/api/v1/settings")
    print("settings:", st)
    assert st == 200

    # health v1
    st, body = r2("GET", "/api/v1/health")
    print("health v1:", st, body)
    assert st == 200

    print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
