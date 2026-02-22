"""Password hashing utilities using argon2id via passlib.

Argon2id is the recommended password hashing algorithm as of 2024.
It's more secure than bcrypt and doesn't have the 72-byte password limitation.
"""
from passlib.context import CryptContext

# Use argon2id which is more secure and has no password length limitations
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password using argon2id.
    
    Args:
        password: The plaintext password to hash
        
    Returns:
        The hashed password string
        
    Raises:
        ValueError: If password is empty
    """
    if not password:
        raise ValueError("Password cannot be empty")
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an argon2id hash.
    
    Args:
        plain_password: The plaintext password to verify
        hashed_password: The hashed password to verify against
        
    Returns:
        True if the password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)
