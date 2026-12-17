"""Publication d'un thème dans ZEBU-Screen-themes, par l'API de GitHub.

Connexion : « device flow » (l'utilisateur tape un code sur github.com/login/device ; pas de secret dans le
Studio, droit demandé : public_repo). Le jeton est rangé dans le coffre du système (keyring), jamais dans un
fichier ni un journal.

Publication : copie du dépôt (fork) — ou, pour le propriétaire du dépôt, une branche dans le dépôt lui-même —,
branche theme/<id>, UN commit avec les fichiers du dossier du thème, proposition (pull request) vers main.
Jamais d'écriture sur main.

Les adresses peuvent être remplacées par des variables d'environnement (tests sur un faux GitHub).
"""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from . import VERSION

# OAuth App « ZEBU Theme Studio » (Settings > Developer settings > OAuth Apps, Device Flow coché).
# Le client_id est public : il peut être dans le code. Il n'y a pas de secret.
CLIENT_ID = os.environ.get("ZEBU_STUDIO_CLIENT_ID", "Ov23liCSIoYdWcE4nR9r")
SCOPE = "public_repo"
OWNER, REPO = "Luigi084", "ZEBU-Screen-themes"
WEB = os.environ.get("ZEBU_STUDIO_GITHUB_WEB", "https://github.com").rstrip("/")
API = os.environ.get("ZEBU_STUDIO_GITHUB_API", "https://api.github.com").rstrip("/")
RAW = os.environ.get("ZEBU_STUDIO_THEMES_RAW", f"https://raw.githubusercontent.com/{OWNER}/{REPO}/main").rstrip("/")
AGENT = f"ZEBU-Theme-Studio/{VERSION}"
KEYRING = ("zebu-theme-studio", "github")
INDEX_FORMAT = 1


class GitHubError(Exception):
    def __init__(self, message, status=0, data=None):
        super().__init__(message)
        self.status, self.data = status, data or {}


def _request(url, data=None, token="", method=None, accept="application/vnd.github+json", form=False, timeout=20):
    headers = {"User-Agent": AGENT, "Accept": accept}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        if API.startswith("https://api.github.com") and not form:
            headers["X-GitHub-Api-Version"] = "2022-11-28"
    req = urllib.request.Request(url, data=body, headers=headers, method=method or ("POST" if data is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw) if raw else {}
        except ValueError:
            payload = {"message": raw[:200].decode("utf-8", "replace")}
        raise GitHubError(payload.get("message") or f"HTTP {e.code}", e.code, payload) from None


# ---------------------------------------------------------------- jeton

def load_token():
    try:
        import keyring
        return keyring.get_password(*KEYRING) or ""
    except Exception:
        return ""


def save_token(token):
    """Range le jeton dans le coffre du système. False s'il n'y a pas de coffre utilisable."""
    try:
        import keyring
        keyring.set_password(*KEYRING, token)
        return True
    except Exception:
        return False


def forget_token():
    try:
        import keyring
        keyring.delete_password(*KEYRING)
    except Exception:
        pass


# ---------------------------------------------------------------- connexion (device flow)

def device_start():
    """→ {device_code, user_code, verification_uri, interval, expires_in}"""
    if not CLIENT_ID:
        raise GitHubError("client_id")
    _, d = _request(f"{WEB}/login/device/code", {"client_id": CLIENT_ID, "scope": SCOPE},
                    accept="application/json", form=True)
    if "device_code" not in d:
        raise GitHubError(d.get("error_description") or d.get("error") or "device flow")
    return d


def device_poll(device_code):
    """Une interrogation. → (jeton, ""), ("", "pending"), ("", "slow_down") ; exception si refusé ou expiré."""
    _, d = _request(f"{WEB}/login/oauth/access_token",
                    {"client_id": CLIENT_ID, "device_code": device_code,
                     "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}, accept="application/json", form=True)
    if d.get("access_token"):
        return d["access_token"], ""
    err = d.get("error", "")
    if err == "authorization_pending":
        return "", "pending"
    if err == "slow_down":
        return "", "slow_down"
    raise GitHubError(err or "device flow", data=d)


# ---------------------------------------------------------------- lecture publique

def fetch_index():
    """index.json du catalogue → {id: ligne}. Lève GitHubError si le format est trop récent."""
    req = urllib.request.Request(f"{RAW}/index.json", headers={"User-Agent": AGENT, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    if int(data.get("format", 1)) > INDEX_FORMAT:
        raise GitHubError("format")
    return {row["id"]: row for row in data.get("themes", [])}


# ---------------------------------------------------------------- client

class Client:
    def __init__(self, token):
        self.token = token
        self.login = ""

    def get(self, path):
        return _request(API + path, token=self.token)[1]

    def post(self, path, data):
        return _request(API + path, data, token=self.token)[1]

    def patch(self, path, data):
        return _request(API + path, data, token=self.token, method="PATCH")[1]

    def me(self):
        self.login = self.get("/user")["login"]
        return self.login

    # --------------------------------------------------------------- publication
    def publish(self, tid, files, title, body, step=lambda text: None):
        """files : {nom: octets}, écrits dans themes/<tid>/ ; les autres fichiers de ce dossier sont retirés.
        Renvoie {"number", "url", "sha", "branch", "repo"}."""
        if not self.login:
            self.me()
        upstream = f"/repos/{OWNER}/{REPO}"
        own = self.login.lower() == OWNER.lower()
        if own:
            target = upstream                                        # le propriétaire : une branche, pas de copie
        else:
            step("fork")
            fork = self.post(f"{upstream}/forks", {"default_branch_only": True})
            target = f"/repos/{fork['full_name']}" if fork.get("full_name") else f"/repos/{self.login}/{REPO}"
            for _ in range(30):                                       # la copie est faite en arrière-plan
                try:
                    self.get(f"{target}/git/ref/heads/main")
                    break
                except GitHubError as e:
                    if e.status not in (404, 409):
                        raise
                    time.sleep(2)
            try:
                self.post(f"{target}/merge-upstream", {"branch": "main"})
            except GitHubError:
                pass                                                  # copie en avance ou divergente : on part du dépôt d'origine

        step("base")
        base_sha = self.get(f"{upstream}/git/ref/heads/main")["object"]["sha"]
        base_tree = self.get(f"{upstream}/git/commits/{base_sha}")["tree"]["sha"]
        folder = f"themes/{tid}"
        old = []
        try:
            listing = self.get(f"{upstream}/contents/{folder}?ref={base_sha}")
            old = [x["name"] for x in listing if isinstance(x, dict) and x.get("type") == "file"]
        except GitHubError as e:
            if e.status != 404:
                raise

        step("upload")
        tree = []
        for name, data in files.items():
            blob = self.post(f"{target}/git/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})
            tree.append({"path": f"{folder}/{name}", "mode": "100644", "type": "blob", "sha": blob["sha"]})
        for name in old:
            if name not in files:                                     # image retirée ou changée de format
                tree.append({"path": f"{folder}/{name}", "mode": "100644", "type": "blob", "sha": None})
        new_tree = self.post(f"{target}/git/trees", {"base_tree": base_tree, "tree": tree})["sha"]
        commit = self.post(f"{target}/git/commits", {"message": title, "tree": new_tree, "parents": [base_sha]})["sha"]

        step("branch")
        branch = f"theme/{tid}"
        try:
            self.post(f"{target}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit})
        except GitHubError as e:
            if e.status != 422:
                raise
            self.patch(f"{target}/git/refs/heads/{branch}", {"sha": commit, "force": True})

        step("pull")
        head = f"{self.login}:{branch}"
        try:
            pr = self.post(f"{upstream}/pulls", {"title": title, "head": head, "base": "main", "body": body,
                                                  "maintainer_can_modify": True})
        except GitHubError as e:
            if e.status != 422:
                raise
            found = self.get(f"{upstream}/pulls?state=open&head={urllib.parse.quote(head)}")
            if not found:
                raise
            pr = found[0]                                             # proposition déjà ouverte : le commit la met à jour
            try:
                self.patch(f"{upstream}/pulls/{pr['number']}", {"title": title, "body": body})
            except GitHubError:
                pass
        return {"number": pr["number"], "url": pr["html_url"], "sha": commit, "branch": branch,
                "repo": target.replace("/repos/", "")}

    # --------------------------------------------------------------- suivi
    def status(self, number):
        """→ {"state": checking|failed|waiting|approval|accepted|closed, "detail": texte, "url"}"""
        upstream = f"/repos/{OWNER}/{REPO}"
        pr = self.get(f"{upstream}/pulls/{number}")
        out = {"url": pr["html_url"], "detail": ""}
        if pr.get("merged"):
            out["state"] = "accepted"
            return out
        if pr.get("state") == "closed":
            out["state"] = "closed"
            out["detail"] = self._last_words(number)
            return out
        runs = self.get(f"{upstream}/commits/{pr['head']['sha']}/check-runs").get("check_runs", [])
        reviews = self.get(f"{upstream}/pulls/{number}/reviews")
        asked = [r for r in reviews if r.get("state") == "CHANGES_REQUESTED"]
        if asked:
            out["state"], out["detail"] = "failed", (asked[-1].get("body") or "").strip()
        elif any(r.get("conclusion") in ("failure", "cancelled", "timed_out") for r in runs):
            bad = next(r for r in runs if r.get("conclusion") in ("failure", "cancelled", "timed_out"))
            out["state"] = "failed"
            out["detail"] = ((bad.get("output") or {}).get("summary") or "").strip()
            out["url"] = bad.get("html_url") or out["url"]
        elif any(r.get("conclusion") == "action_required" for r in runs) or not runs:
            out["state"] = "approval" if runs else "checking"
        elif any(r.get("status") != "completed" for r in runs):
            out["state"] = "checking"
        else:
            out["state"] = "waiting"                                  # contrôle vert : reste l'accord de Luigi
        return out

    def _last_words(self, number):
        try:
            comments = self.get(f"/repos/{OWNER}/{REPO}/issues/{number}/comments")
            return (comments[-1].get("body") or "").strip() if comments else ""
        except GitHubError:
            return ""


def new_file_url(tid, content):
    """Étape sans compte : GitHub ouvre l'éditeur avec le fichier prérempli et fait lui-même la copie du dépôt."""
    q = urllib.parse.urlencode({"filename": f"themes/{tid}/theme.json", "value": content})
    return f"{WEB}/{OWNER}/{REPO}/new/main?{q}"


def edit_file_url(tid):
    return f"{WEB}/{OWNER}/{REPO}/edit/main/themes/{tid}/theme.json"
