"""Entry point for web hosts that want a WSGI "application" (PythonAnywhere, gunicorn, ...).

Example for gunicorn:   gunicorn wsgi:application
"""
from app import create_app

application = create_app()
