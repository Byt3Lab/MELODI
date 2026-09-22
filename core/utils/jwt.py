from jose import jwt, JWTError # ou 'import jwt' si tu utilises PyJWT
from datetime import datetime, timedelta, timezone

def get_secret_key():
    from core.utils import read_file, join_paths, path_exist, write_file
    from core import PATH_DIR_CONFIG

    path_file = join_paths(PATH_DIR_CONFIG, "jwt_secret_key.txt")
    if path_exist(path_file):
        return read_file(path_file).strip()
    else:
        from core.utils import generate
        key = generate.random_password(128)
        write_file(path_file, key)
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