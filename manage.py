#!/usr/bin/env python
"""Launch the Django project from the workspace root."""
import os
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent / "smart-parking-project"
sys.path.insert(0, str(PROJECT_DIR))

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "smart_parking.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
