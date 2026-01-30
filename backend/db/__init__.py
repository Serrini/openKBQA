"""数据库抽象层"""
from .base import DatabaseClient
from .factory import get_db_client

__all__ = ['DatabaseClient', 'get_db_client']

