import sys
from pathlib import Path

# Tests share fixtures (test_classfile.py) by import.
sys.path.insert(0, str(Path(__file__).parent))
