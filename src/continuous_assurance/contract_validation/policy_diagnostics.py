"""Render OPA failures using caller-established module identities.

OPA sees filesystem paths, including temporary copies of captured modules.
Diagnostics retain its useful detail while replacing those execution paths
before callers apply their message limit.
"""


def failure_message(stderr: str, stdout: str, identities: dict[str, str]) -> str:
    message = (stderr + stdout).strip()
    for path in sorted(identities, key=len, reverse=True):
        message = message.replace(path, identities[path])
    return message or "OPA rejected the policy."
