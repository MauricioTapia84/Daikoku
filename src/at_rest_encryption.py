import base64
import hashlib
import os


class AtRestEncryption:
    """Cifrado opcional de payload JSON con Fernet derivado de una clave local."""

    def __init__(self, key: str | None = None):
        env_key = key or os.getenv("DAIKOKU_MEMORY_ENCRYPTION_KEY")
        self.enabled = bool(env_key)
        self._fernet = None
        if env_key:
            try:
                from cryptography.fernet import Fernet
                digest = hashlib.sha256(str(env_key).encode("utf-8")).digest()
                derived = base64.urlsafe_b64encode(digest)
                self._fernet = Fernet(derived)
            except (ImportError, ValueError):
                self.enabled = False

    def encrypt_json(self, payload: dict) -> dict:
        if not self.enabled or self._fernet is None:
            return {"encrypted": False, "payload": payload}
        import json
        token = self._fernet.encrypt(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return {"encrypted": True, "payload": token.decode("utf-8")}

    def decrypt_json(self, envelope: dict) -> dict:
        if not envelope.get("encrypted"):
            return envelope.get("payload", {})
        if not self.enabled or self._fernet is None:
            return {}
        import json
        plain = self._fernet.decrypt(str(envelope["payload"]).encode("utf-8"))
        return json.loads(plain.decode("utf-8"))

    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "backend": "cryptography.fernet" if self.enabled else "disabled",
            "key_source": "DAIKOKU_MEMORY_ENCRYPTION_KEY" if self.enabled else "none",
        }
