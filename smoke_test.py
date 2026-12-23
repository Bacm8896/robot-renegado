"""Pruebas sin ventana de todo el juego: `python smoke_test.py` (termina con OK).

Las pruebas viven en tests/ y se corren con pytest (`pytest`). Este archivo las lanza todas, para quien siga usando el
comando de siempre; los argumentos extra pasan a pytest (p. ej. `python smoke_test.py tests/test_ui.py`)."""
import os
import sys

try:
    import pytest
except ImportError:
    sys.exit("Falta pytest: pip install -r requirements-dev.txt")

os.chdir(os.path.dirname(os.path.abspath(__file__)))
rc = pytest.main(["-q", *sys.argv[1:]])
if rc == 0:
    print("OK")
sys.exit(int(rc))
