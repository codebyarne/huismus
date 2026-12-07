import os
import sys
from pathlib import Path

import pytest

if __name__ == "__main__":
    here = Path(__file__).parent
    os.chdir(here.parent)
    args = ["-vv", "-rA", "-s", "--no-header", "-p", "no:cacheprovider", str(here)]
    code = pytest.main(args + sys.argv[1:])
    print(f">>>>>>>>>> EXIT {code} <<<<<<<<<<")
