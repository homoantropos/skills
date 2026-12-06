#!/usr/bin/env python3
"""Mask secret-like values in files hom-safe-entry or hom-break-test wrote, in place.

Run on every handoff, spec and sidecar before finishing: a value copied from the code
under test (a token in a header, a key in a config literal) must not end up in a report,
a handoff or a committed spec. Replaces each with [REDACTED: <kind>] and prints counts
and kinds only -- never a value. Based on the patterns of hom-pr-comments-prep, widened
for code: names ending in "key" (authKey, x-api-key), Basic auth, template strings, and
values from 4 characters.

A false positive is cheaper than a leak, but it can change a spec's test data: when a
spec had anything redacted, re-read the affected lines before running it.

Usage: python3 redact_secrets.py <file> [<file> ...]
Exit 0 always; read the printed counts. Touches only the files named.
"""
import re
import sys

# PWD and OLDPWD are the shell's directories, so pwd needs a prefix other than OLD (DB_PWD).
# "key" needs a prefix too (authKey, signing_key, x-api-key): a bare `key` is usually a map key.
SECRET_NAME = (r"(?:password|passwd|(?<=[A-Za-z0-9_-])(?<![Oo][Ll][Dd])pwd|secret|"
               r"(?<=[A-Za-z0-9_-])key|token|credentials?|auth)")
# Values that are clearly not secrets: references and placeholders. No path rule: base64 keys
# may start with "/", and a missed leak is worse than a false alarm.
NOT_SECRET = re.compile(r"[$<{].*|[xX*._-]+|(?i:changeme|example\w*|placeholder|dummy|your[_-]?\w*|\w*_here|redacted.*)")

# (kind, pattern). Group "v" is replaced when present, else the whole match.
SECRETS = [
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"),
    ("credentials in URL", r"\b[a-z][a-z0-9+.-]*://(?P<v>[^\s/:@]+:[^\s/@]+)@"),
    ("AWS key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("GitHub token", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("API key", r"\b(?:sk-[A-Za-z0-9_-]{20,}|[rs]k_(?:live|test)_[0-9A-Za-z]{16,}|AIza[0-9A-Za-z_-]{35})"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("bearer token", r"(?i)\bbearer\s+(?P<v>[A-Za-z0-9._~+/=-]{8,})"),
    ("basic auth", r"(?i)\bbasic\s+(?P<v>[A-Za-z0-9+/=]{8,})"),
    # name = "value" / name: 'value' / 'x-api-key': `value` in code. The name must END with
    # the keyword: dbPassword, API_TOKEN, client_secret, authKey match; tokenizer, maxTokens
    # and PASSWORD_MIN_LENGTH don't.
    ("secret", rf"(?i)(?<![A-Za-z0-9_-])(?P<k>[A-Za-z0-9_-]*{SECRET_NAME})(?![A-Za-z0-9_])[\"'`]?\s*[:=]\s*(?P<q>[\"'`])(?P<v>[^\"'`\s]{{4,}})(?P=q)"),
    # KEY=value in env files
    ("secret", rf"(?im)^\s*(?:export\s+)?(?P<k>[A-Z0-9_]*{SECRET_NAME})\s*=\s*(?P<v>[^\s\"']{{4,}})\s*$"),
]
SECRETS = [(kind, re.compile(rx, re.M)) for kind, rx in SECRETS]


def redact(text):
    """Return (text with secret-like values replaced, count, kinds found)."""
    count, kinds = 0, set()
    for kind, rx in SECRETS:
        def sub(m, kind=kind, rx=rx):
            nonlocal count
            if "v" not in rx.groupindex:
                count += 1
                kinds.add(kind)
                return f"[REDACTED: {kind}]"
            value = m.group("v")
            if (NOT_SECRET.fullmatch(value)
                    or value.lower() == (m.groupdict().get("k") or "").lower()  # i18n: "password": "Password"
                    or (not value.isascii() and re.fullmatch(r"[^\W\d_]+", value))):  # i18n: "password": "Пароль"
                return m.group(0)
            count += 1
            kinds.add(kind)
            whole, start = m.group(0), m.start()
            return whole[:m.start("v") - start] + f"[REDACTED: {kind}]" + whole[m.end("v") - start:]
        text = rx.sub(sub, text)
    return text, count, kinds


def main(paths):
    total = 0
    for path in paths:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError as exc:
            print(f"{path}: not read ({exc.strerror})")
            continue
        text, count, kinds = redact(text)
        if count:
            open(path, "w", encoding="utf-8").write(text)
        total += count
        print(f"{path}: {count} redacted" + (f" ({', '.join(sorted(kinds))})" if kinds else ""))
    print(f"total redacted: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
