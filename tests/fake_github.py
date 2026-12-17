"""Faux GitHub, juste ce que le Studio utilise : device flow, fork, API git (blobs, trees, commits, refs),
propositions (pulls), contrôles (check-runs), avis (reviews) et index.json brut.

    python3 tests/fake_github.py PORT [dépôt-de-thèmes]

Il garde un vrai modèle des fichiers : on peut vérifier ce qu'une proposition contient vraiment.
"""
import base64
import hashlib
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

OWNER, REPO = "Luigi084", "ZEBU-Screen-themes"


class Git:
    """Objets git simplifiés : un arbre est un dict chemin → sha de blob."""

    def __init__(self, files):
        self.blobs, self.trees, self.commits, self.refs = {}, {}, {}, {}
        tree = {}
        for path, data in files.items():
            tree[path] = self.blob(data)
        t = self.tree(tree)
        self.base = self.commit(t, [], "base")

    def _sha(self, kind, data):
        return hashlib.sha1(kind.encode() + data).hexdigest()

    def blob(self, data):
        sha = self._sha("blob", data)
        self.blobs[sha] = data
        return sha

    def tree(self, entries):
        sha = self._sha("tree", json.dumps(sorted(entries.items())).encode())
        self.trees[sha] = dict(entries)
        return sha

    def commit(self, tree, parents, message):
        sha = self._sha("commit", json.dumps([tree, parents, message]).encode())
        self.commits[sha] = {"tree": tree, "parents": parents, "message": message}
        return sha

    def files(self, commit):
        t = self.trees[self.commits[commit]["tree"]]
        return {p: self.blobs[s] for p, s in t.items()}


class Fake:
    def __init__(self, themes_dir):
        files = {}
        for d, _, names in os.walk(os.path.join(themes_dir, "themes")):
            for n in names:
                full = os.path.join(d, n)
                with open(full, "rb") as f:
                    files[os.path.relpath(full, themes_dir).replace(os.sep, "/")] = f.read()
        self.index = open(os.path.join(themes_dir, "index.json"), "rb").read()
        self.git = Git(files)                  # objets partagés entre le dépôt et ses copies, comme sur GitHub
        self.repos = {f"{OWNER}/{REPO}": {"heads/main": self.git.base}}
        self.login, self.token, self.polls = "testeur", "jeton-de-test", 0
        self.pulls, self.forks_requested, self.log = [], 0, []
        self.fork_ready_after = 2              # la copie n'est visible qu'après quelques lectures
        self.check = "success"                 # résultat du contrôle automatique des propositions
        self.reviews = []
        self.lock = threading.Lock()


def handler(fake):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj).encode() if not isinstance(obj, bytes) else obj
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            if self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
                return {k: v[0] for k, v in parse_qs(raw.decode()).items()}
            return json.loads(raw) if raw else {}

        def _auth(self):
            if self.headers.get("Authorization") != f"Bearer {fake.token}":
                self._send(401, {"message": "Bad credentials"})
                return False
            return True

        def do_GET(self):
            u = urlparse(self.path)
            p, q = u.path, parse_qs(u.query)
            with fake.lock:
                fake.log.append(("GET", p))
            if p == "/raw/index.json":
                return self._send(200, fake.index)
            if p == "/user":
                return self._auth() and self._send(200, {"login": fake.login})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/ref/heads/(.+)", p)
            if m:
                repo = fake.repos.get(m[1])
                if repo is None:
                    if m[1] == f"{fake.login}/{REPO}" and fake.forks_requested:
                        fake.fork_ready_after -= 1
                        if fake.fork_ready_after <= 0:
                            fake.repos[m[1]] = {"heads/main": fake.repos[f"{OWNER}/{REPO}"]["heads/main"]}
                            repo = fake.repos[m[1]]
                    if repo is None:
                        return self._send(404, {"message": "Not Found"})
                sha = repo.get("heads/" + m[2])
                return self._send(200, {"object": {"sha": sha}}) if sha else self._send(404, {"message": "Not Found"})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/commits/(\w+)", p)
            if m:
                c = fake.git.commits.get(m[2])
                return self._send(200, {"sha": m[2], "tree": {"sha": c["tree"]}}) if c else self._send(404, {"message": "Not Found"})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/contents/(.+)", p)
            if m:
                ref = q.get("ref", [fake.repos[m[1]]["heads/main"]])[0]
                files = fake.git.files(ref)
                pre = m[2].rstrip("/") + "/"
                names = sorted({k[len(pre):] for k in files if k.startswith(pre) and "/" not in k[len(pre):]})
                if not names:
                    return self._send(404, {"message": "Not Found"})
                return self._send(200, [{"name": n, "type": "file", "path": pre + n} for n in names])
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/pulls", p)
            if m:
                head = q.get("head", [""])[0]
                return self._send(200, [pr for pr in fake.pulls if pr["_head"] == head and pr["state"] == "open"])
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/pulls/(\d+)", p)
            if m:
                pr = fake.pulls[int(m[1]) - 1]
                return self._send(200, {k: v for k, v in pr.items() if not k.startswith("_")})
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/pulls/(\d+)/reviews", p)
            if m:
                return self._send(200, fake.reviews)
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/commits/(\w+)/check-runs", p)
            if m:
                runs = [] if fake.check is None else [{
                    "status": "in_progress" if fake.check == "running" else "completed",
                    "conclusion": None if fake.check == "running" else fake.check,
                    "html_url": "http://fake/run/1", "output": {"summary": "refusé  essai\n- « text » sur « bg » : contraste 2.0"}}]
                return self._send(200, {"check_runs": runs})
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/issues/(\d+)/comments", p)
            if m:
                return self._send(200, [])
            self._send(404, {"message": "Not Found"})

        def do_PATCH(self):
            if not self._auth():
                return
            p, d = urlparse(self.path).path, self._body()
            with fake.lock:
                fake.log.append(("PATCH", p))
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/refs/heads/(.+)", p)
            if m:
                fake.repos[m[1]]["heads/" + m[2]] = d["sha"]
                return self._send(200, {"object": {"sha": d["sha"]}})
            m = re.fullmatch(rf"/repos/{OWNER}/{REPO}/pulls/(\d+)", p)
            if m:
                fake.pulls[int(m[1]) - 1].update({k: v for k, v in d.items() if k in ("title", "body")})
                return self._send(200, {})
            self._send(404, {"message": "Not Found"})

        def do_POST(self):
            p, d = urlparse(self.path).path, self._body()
            with fake.lock:
                fake.log.append(("POST", p))
            if p == "/login/device/code":
                return self._send(200, {"device_code": "dc-1", "user_code": "ABCD-1234", "verification_uri": "http://fake/login/device",
                                        "interval": 1, "expires_in": 900})
            if p == "/login/oauth/access_token":
                fake.polls += 1
                if fake.polls < 2:
                    return self._send(200, {"error": "authorization_pending"})
                return self._send(200, {"access_token": fake.token, "token_type": "bearer", "scope": "public_repo"})
            if not self._auth():
                return
            if p == f"/repos/{OWNER}/{REPO}/forks":
                if fake.login == OWNER:
                    return self._send(422, {"message": "cannot fork own repository"})
                fake.forks_requested += 1
                return self._send(202, {"full_name": f"{fake.login}/{REPO}"})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/merge-upstream", p)
            if m:
                fake.repos[m[1]]["heads/main"] = fake.repos[f"{OWNER}/{REPO}"]["heads/main"]
                return self._send(200, {"message": "ok"})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/blobs", p)
            if m:
                data = base64.b64decode(d["content"]) if d.get("encoding") == "base64" else d["content"].encode()
                return self._send(201, {"sha": fake.git.blob(data)})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/trees", p)
            if m:
                base = dict(fake.git.trees[d["base_tree"]]) if d.get("base_tree") else {}
                for e in d["tree"]:
                    if e["sha"] is None:
                        base.pop(e["path"], None)
                    else:
                        base[e["path"]] = e["sha"]
                return self._send(201, {"sha": fake.git.tree(base)})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/commits", p)
            if m:
                return self._send(201, {"sha": fake.git.commit(d["tree"], d["parents"], d["message"])})
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)/git/refs", p)
            if m:
                key = d["ref"].replace("refs/", "", 1)
                if key in fake.repos[m[1]]:
                    return self._send(422, {"message": "Reference already exists"})
                if key == "heads/main":
                    return self._send(403, {"message": "never main"})
                fake.repos[m[1]][key] = d["sha"]
                return self._send(201, {"ref": d["ref"]})
            if p == f"/repos/{OWNER}/{REPO}/pulls":
                owner, _, branch = d["head"].partition(":")
                if any(pr["_head"] == d["head"] and pr["state"] == "open" for pr in fake.pulls):
                    return self._send(422, {"message": "A pull request already exists"})
                repo = f"{owner}/{REPO}" if owner != OWNER else f"{OWNER}/{REPO}"
                n = len(fake.pulls) + 1
                fake.pulls.append({"number": n, "html_url": f"http://fake/{OWNER}/{REPO}/pull/{n}", "state": "open",
                                   "merged": False, "title": d["title"], "body": d.get("body", ""),
                                   "head": {"sha": fake.repos[repo]["heads/" + branch]}, "_head": d["head"],
                                   "_repo": repo, "_branch": branch})
                return self._send(201, {"number": n, "html_url": fake.pulls[-1]["html_url"]})
            self._send(404, {"message": "Not Found"})

    return H


def start(port, themes_dir):
    fake = Fake(themes_dir)
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler(fake))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return fake, srv


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18080
    root = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "themes")
    start(port, root)
    print(f"faux GitHub sur http://127.0.0.1:{port}", flush=True)
    threading.Event().wait()
