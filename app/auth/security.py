import hashlib
import hmac

from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_token(token: str) -> str:
    """
    Refresh tokens are never stored raw. We store a SHA-256 hash so that a
    database leak does not expose usable tokens (SHA-256 is fine here since
    the token itself is a long, high-entropy random JWT — not a
    low-entropy user secret that needs slow hashing like bcrypt).
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token_hash(token: str, token_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), token_hash)
