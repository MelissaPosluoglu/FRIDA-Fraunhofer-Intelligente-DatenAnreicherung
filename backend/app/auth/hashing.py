from passlib.context import CryptContext

# Initialize password hashing context with bcrypt as the default scheme
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """
    Hash a plain text password using bcrypt.
    
    Args:
        password (str): The plain text password.
    
    Returns:
        str: The securely hashed password.
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

"""
    Verify a plain text password against its hashed version.
    
    Args:
        plain_password (str): The user-provided password in plain text.
        hashed_password (str): The stored hashed password.
    
    Returns:
        bool: True if the password matches, False otherwise.
    """