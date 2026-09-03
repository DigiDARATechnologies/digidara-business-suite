import os
import sys

import pytest
from flask import Flask, g

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def context_app():
    app = Flask(__name__)
    app.config.update(TESTING=True)
    return app
