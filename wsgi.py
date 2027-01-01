"""
WSGI entry point for gunicorn.

The app/ package shadows app.py on import, so "app:app" cannot work;
load app.py by path instead.
"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "flask_app", os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

app = _module.app
