import os
from jose import jwt, JWTError # ou 'import jwt' si tu utilises PyJWT
from datetime import datetime, timedelta, timezone

_CACHED_JWT_SECRET: str | None = None


def invalidate_secret_cache() -> None:
    """Invalide le cache RAM de la clé JWT (à appeler après rotation)."""
    global _CACHED_JWT_SECRET
    _CACHED_JWT_SECRET = None


def get_secret_key():
    global _CACHED_JWT_SECRET
    env_key = os.environ.get("MELODI_JWT_SECRET_KEY")
    if env_key and str(env_key).strip():
        return str(env_key).strip()

    if _CACHED_JWT_SECRET:
        return _CACHED_JWT_SECRET

    from core.utils import get_config, save_config

    key = get_config("jwt_secret_key")
    if key and str(key).strip():
        _CACHED_JWT_SECRET = str(key).strip()
        return _CACHED_JWT_SECRET
    else:
        from core.utils import generate
        key = generate.random_password(128)
        if os.environ.get("MELODI_DEPLOYMENT_PROFILE", "basic").strip().lower() not in ("advanced", "ultimate"):
            save_config("jwt_secret_key", key)
        _CACHED_JWT_SECRET = key
        return key

class JwtUtils:
    ALGORITHM = "HS256"

    @classmethod
    def get_secret(cls) -> str:
        return get_secret_key()

    @property
    def SECRET(self):
        return get_secret_key()

    @staticmethod
    def encode(payload: dict, expires_in_hours: int = 24) -> str:
        to_encode = payload.copy()
        expire = datetime.now(timezone.utc) + timedelta(hours=expires_in_hours)
        to_encode.update({"exp": expire})
        
        encoded = jwt.encode(to_encode, get_secret_key(), algorithm=JwtUtils.ALGORITHM)
        
        # Sécurité : Si le résultat est en bytes, on le convertit en string standard
        if isinstance(encoded, bytes):
            return encoded.decode("utf-8")
        return encoded

    @staticmethod
    def decode(encoded: str) -> dict | None:
        """Décode et vérifie un token. Retourne le payload ou None si invalide/expiré."""
        try:
            decoded = jwt.decode(encoded, get_secret_key(), algorithms=[JwtUtils.ALGORITHM])
            return decoded
        except (jwt.ExpiredSignatureError, jwt.JWTError):
            # Le token a expiré ou la signature a été modifiée/trafiquée
            return None