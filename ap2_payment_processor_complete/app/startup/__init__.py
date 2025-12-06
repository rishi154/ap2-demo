"""Startup initialization modules"""
from app.startup.database_init import initialize_database
from app.startup.agent_init import initialize_agents
from app.startup.a2a_registration import register_with_a2a

__all__ = ['initialize_database', 'initialize_agents', 'register_with_a2a']
