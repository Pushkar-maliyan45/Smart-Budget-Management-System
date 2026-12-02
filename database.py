"""Database initialization helper for Smart Budget Management System.
Run app.py to create or upgrade all required tables without deleting existing records.
"""
from app import initialize_database

if __name__ == '__main__':
    initialize_database()
    print('Database initialized successfully.')
