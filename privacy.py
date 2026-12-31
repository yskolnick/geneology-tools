"""Local release gate. Never print matched content or upload review data."""
import hashlib
import os
import pathlib
import re
import subprocess
import sys

os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
Path = pathlib.Path
REPO = "yskolnick/geneology-tools"
REMOTE = "https://github.com/" + REPO + ".git"
CHECK = "--reviewed-for-privacy"


def require(ok, message="Privacy review required or stale. Stop before publishing."):
    if not ok:
        raise SystemExit(message)


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL)


def git(*args):
    return run("git", *args).strip().decode()


def scan(data):
    require(len(data) <= 512000 and b"\0" not in data, "Unsupported content. Hold for review.")
    text = data.decode("utf8").casefold()
    require(not re.search(
        r"[^\s@]+@[^\s@]+\.[a-z]+|(?:\+?\d[ ().-]*){10,}|/users/|/home/|[a-z]:\\users\\|"
        r"mail\.google|drive\.google|docs\.google|libfile_|-----begin .*private key|"
        r"gh[pousr]_[a-z0-9]{15,}|github_pat_|sk-[\w-]{16,}|https?://\S+\?\S+|"
        r"data:[^ ]*base64|!\[|<img\b|[a-z0-9+/]{64,}|[\u200b-\u200f\u202a-\u202e\ufeff]", text
    ), "Possible private content. Review locally.")
    require(not any(word in text for word in terms), "Local exclusion matched. Hold privately.")


def receipt(kind, values, approve=False):
    path = state / kind
    fingerprint = hashlib.sha256()
    for value in [*values, policy]:
        fingerprint.update(len(value).to_bytes(8, "big"))
        fingerprint.update(value)
    digest = fingerprint.hexdigest()
    if approve:
        path.write_text(digest)
    else:
        require(path.is_file() and path.read_text() == digest)


def treecheck(tree):
    for row in run("git", "ls-tree", "-rz", tree, "--", "skills").split(b"\0"):
        if not row:
            continue
        metadata, path = row.split(b"\t", 1)
        mode, kind, oid = metadata.split()
        require(mode == b"100644" and kind == b"blob" and
                re.fullmatch(rb"skills/[a-z0-9-]+/SKILL\.md", path),
                "Only plain-text skill instructions may pass this release route.")
        scan(path)
        scan(run("git", "cat-file", "blob", oid.decode()))


def context():
    require(git("config", "--get", "core.hooksPath") == ".githooks")
    require(git("remote", "get-url", "--push", "--all", "origin") == REMOTE)
    branch = git("symbolic-ref", "--short", "HEAD")
    require(re.fullmatch(r"skill/[a-z0-9-]+", branch), "Use a generic skill branch.")
    scan(branch.encode())
    return branch


def staged(message=None, approve=False):
    branch = context()
    base = git("rev-parse", "refs/remotes/origin/main")
    require(git("rev-parse", "HEAD") == base, "Start a fresh branch from origin/main.")
    tree = git("write-tree")
    changes(base, tree)
    identity = [run("git", "var", "GIT_" + role + "_IDENT").rsplit(b">", 1)[0]
                for role in ("AUTHOR", "COMMITTER")]
    for person in identity:
        require(person.endswith(b"@users.noreply.github.com"), "Use a GitHub no-reply address.")
    data = [base.encode(), branch.encode(), tree.encode(), *identity]
    if message is not None:
        scan(message)
        receipt("message", data + [message.rstrip()], approve)
    receipt("tree", data, approve)


def changes(base, target):
    paths = run("git", "diff", "--no-renames", "--name-only", "-z", base, target).split(b"\0")
    require(any(paths), "No skill changes.")
    for path in filter(None, paths):
        require(re.fullmatch(rb"skills/[a-z0-9-]+/SKILL\.md", path),
                "Infrastructure changes need a separate security review.")
        scan(path)
    treecheck(target)


def published_candidate(approve=False):
    branch = context()
    head = git("rev-parse", "HEAD")
    base = git("rev-parse", "refs/remotes/origin/main")
    require(git("show", "-s", "--format=%P", head) == base, "Only one reviewed commit per branch.")
    headers = run("git", "cat-file", "commit", head).split(b"\n\n", 1)[0].splitlines()
    require([h.split(b" ", 1)[0] for h in headers] ==
            [b"tree", b"parent", b"author", b"committer"],
            "Extra commit metadata needs separate review.")
    changes(base, head)
    message = run("git", "show", "-s", "--format=%B", head)
    scan(message)
    identity = [run("git", "show", "-s", "--format="+fmt, head).rstrip()
                for fmt in ("%an <%ae", "%cn <%ce")]
    data = [base.encode(), branch.encode(), git("rev-parse", "HEAD^{tree}").encode(), *identity]
    receipt("tree", data)
    receipt("message", data + [message.rstrip()])
    require(all(x.endswith("@users.noreply.github.com") for x in
                git("show", "-s", "--format=%ae%n%ce", head).splitlines()))
    receipt("push", [branch.encode(), head.encode()], approve)
    return branch, head


def main(action, args):
    if action in ("pre-commit", "commit-msg", "review-index"):
        if action == "pre-commit":
            staged()
        else:
            if action == "review-index":
                require(args[1:] == [CHECK])
            staged(Path(args[0]).read_bytes(), action == "review-index")
    elif action == "review-push":
        require(args == [CHECK])
        published_candidate(True)
    elif action == "pre-push":
        require(args == ["origin", REMOTE])
        branch, head = published_candidate()
        ref = "refs/heads/" + branch
        require(sys.stdin.read().splitlines() == [f"{ref} {head} {ref} " + "0"*40],
                "Push only one new reviewed branch.")
    elif action in ("review-pr", "open-pr"):
        approve = action == "review-pr"
        require(args[2:] == ([CHECK] if approve else []))
        branch, head = published_candidate()
        title, body = args[0], Path(args[1]).read_text(encoding="utf8")
        require(title.strip() and body.strip())
        scan(title.encode())
        scan(body.encode())
        receipt("pr", [head.encode(), branch.encode(), title.encode(), body.encode()], approve)
        if not approve:
            for name, expected in [(branch, head), ("main", git("rev-parse", "origin/main"))]:
                require(run("gh", "api", "--hostname", "github.com", "repos/"+REPO+"/commits/"+name, "--jq", ".sha").strip().decode() == expected)
            run("gh", "api", "--hostname", "github.com", "--method", "POST", "repos/"+REPO+"/pulls",
                "-f", "head="+branch, "-f", "base=main", "-f", "title="+title, "-f", "body="+body)
    else:
        require(False, "Unknown operation.")


if __name__ == "__main__":
    try:
        state = Path(git("rev-parse", "--git-path", "privacy-review"))
        policy = (state / "exclude.txt").read_bytes()
        terms = [s.strip().casefold() for s in policy.decode().splitlines() if s.strip()]
        require(terms, "Configure local exclusions first.")
        main(sys.argv[1], sys.argv[2:])
    except (OSError, ValueError, IndexError, subprocess.CalledProcessError):
        sys.exit("Privacy gate could not complete. Stop and verify locally.")
