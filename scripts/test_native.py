"""Compile original native contracts and actual plugin entry point against an original SDK fixture."""
from __future__ import annotations

from pathlib import Path
import argparse
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run(*, sanitize: bool = False) -> None:
    compiler = shutil.which("g++")
    if compiler is None:
        raise RuntimeError("A trusted C++17 g++ compiler is required; native tests are not silently skipped.")
    with TemporaryDirectory(prefix="leonida-native-tests-") as temporary:
        work = Path(temporary)
        for name in ("contracts", "entrypoint"):
            binary = work / name
            flags = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"] if sanitize else []
            subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", *flags,
                            "-I", str(ROOT / "tests/native"), str(ROOT / f"tests/native/{name}.cpp"),
                            "-o", str(binary)], check=True, cwd=ROOT, timeout=120)
            arguments = [str(binary)]
            if name == "entrypoint":
                data = work / "User settings — 雪"
                data.mkdir()
                arguments.append(str(data))
            subprocess.run(arguments, check=True, cwd=work, timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitize", action="store_true", help="Run AddressSanitizer and UndefinedBehaviorSanitizer")
    run(sanitize=parser.parse_args().sanitize)
