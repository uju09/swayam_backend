import psycopg2
from dotenv import load_dotenv
import os

# Load environment variables from .env
load_dotenv()

# Fetch variables
DATABASE_URL = os.getenv("DATABASE_URL")

# Since the user requested the raw postgresql:// format but our .env has asyncpg:
if DATABASE_URL and "asyncpg" in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("+asyncpg", "")

try:
    print(f"Attempting to connect to: {DATABASE_URL}")
    connection = psycopg2.connect(DATABASE_URL)
    print("Successfully connected!")
    connection.close()
except Exception as e:
    print(f"Failed to connect: {e}")
