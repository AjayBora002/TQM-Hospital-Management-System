"""
HMS Tests Package Initialization
Enables HMS_TEST_MODE so running the test suite never pollutes production TQM CSVs.
Configures test isolation and headless test runners across models, APIs, and Playwright.
"""
import os
import sys

# Ensure project root and src/ are in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(PROJECT_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

# Enforce isolated test mode across all test runners
os.environ["HMS_TEST_MODE"] = "1"
os.environ["FLASK_ENV"] = "testing"
