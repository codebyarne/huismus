import os
import sys
from pathlib import Path

import pytest

if __name__ == "__main__":
    here = Path(__file__).parent
    os.chdir(here.parent)
    code = pytest.main(["-vv", "-rA", "-s", "--no-header", "-p", "no:cacheprovider", str(here)] + sys.argv[1:])
    print(f">>>>>>>>>> EXIT {code} <<<<<<<<<<")
