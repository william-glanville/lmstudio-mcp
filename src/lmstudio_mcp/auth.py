import os

from lmstudio_mcp.registry import InstanceConfig


class MissingInstanceCredentialError(Exception):
    pass


def authentication_headers(instance: InstanceConfig) -> dict[str, str]:
    if instance.authentication_mode != "bearer_env":
        return {}
    token = os.environ.get(instance.credential_env or "")
    if not token:
        raise MissingInstanceCredentialError
    return {"Authorization": f"Bearer {token}"}
