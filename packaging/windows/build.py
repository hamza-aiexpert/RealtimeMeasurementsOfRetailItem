"""Build a portable Windows app that needs no Python and no installation.

    pip install -e ".[gui]"
    python packaging/windows/build.py

It bundles the Python and packages of the environment it runs in, and compiles the launcher
with the C# compiler that ships with Windows. Nothing is downloaded.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGE = ROOT / "src" / "retail_measure"
DIST = ROOT / "dist"

# Top-level packages. Their own dependencies are followed automatically.
REQUIRED = ["numpy", "opencv-python", "kivy"]
# Dependencies of Kivy that only serve features this app does not use.
UNUSED = {"pypiwin32", "pywin32", "pillow", "kivy-deps-gstreamer"}

STDLIB_SKIP = {
    "site-packages", "test", "tests", "idlelib", "tkinter", "turtledemo",
    "ensurepip", "venv", "lib2to3", "__pycache__",
}
DLL_SKIP = ("_test", "_ctypes_test", "_tkinter", "tcl", "tk86")


def normalized(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def distributions() -> list[metadata.Distribution]:
    found: dict[str, metadata.Distribution] = {}
    pending = list(REQUIRED)
    while pending:
        key = normalized(pending.pop())
        if key in found or key in UNUSED:
            continue
        try:
            found[key] = metadata.distribution(key)
        except metadata.PackageNotFoundError:
            sys.exit(f'{key} is missing. Run: pip install -e ".[gui]"')
        for requirement in found[key].requires or []:
            name, _, marker = requirement.partition(";")
            # Skip optional extras and dependencies of other operating systems.
            if "extra ==" in marker:
                continue
            if "sys_platform" in marker and "win32" not in marker:
                continue
            pending.append(re.match(r"[\w.-]+", name.strip()).group())
    return list(found.values())


def copy_python(app: Path) -> None:
    base = Path(sys.base_prefix)
    app.mkdir(parents=True)
    tag = f"python{sys.version_info.major}{sys.version_info.minor}"
    wanted = ["pythonw.exe", "python3.dll", f"{tag}.dll", "vcruntime140.dll", "vcruntime140_1.dll"]
    for name in wanted:
        if (base / name).exists():
            shutil.copy2(base / name, app)
    shutil.copy2(base / "LICENSE.txt", app / "LICENSE-PYTHON.txt")
    shutil.copytree(
        base / "DLLs",
        app / "DLLs",
        ignore=lambda _, names: [
            name for name in names if name.lower().startswith(DLL_SKIP) or name.endswith(".pdb")
        ],
    )
    shutil.copytree(
        base / "Lib",
        app / "Lib",
        ignore=lambda _, names: [name for name in names if name in STDLIB_SKIP],
    )
    # A ._pth file makes Python ignore any other Python installed on the computer.
    # "import site" is still required: Kivy finds its DLLs through that module.
    (app / f"{tag}._pth").write_text("Lib\nDLLs\nLib\\site-packages\nimport site\n", encoding="utf-8")


def copy_packages(app: Path) -> None:
    site = app / "Lib" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    for distribution in distributions():
        for entry in distribution.files or []:
            path = entry.as_posix()
            if "__pycache__" in path or path.endswith(".pyc") or "/examples/" in path:
                continue
            # These files record local paths of the computer that built the app.
            if Path(path).name in {"RECORD", "direct_url.json", "INSTALLER", "REQUESTED"}:
                continue
            if path.startswith("../"):
                # Kivy's SDL, GLEW and ANGLE DLLs live in <prefix>/share.
                if "share/" not in path or not any(dll in path for dll in ("sdl2", "glew", "angle")):
                    continue
                target = app / path[path.index("share/") :]
            else:
                target = site / path
            if not target.resolve().is_relative_to(app.resolve()):
                continue
            source = Path(distribution.locate_file(entry))
            if source.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    shutil.copytree(
        PACKAGE, site / "retail_measure", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )


def compile_launcher(output: Path, version: str) -> None:
    framework = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319"
    compiler = framework / "csc.exe"
    if not compiler.exists():
        sys.exit(f"The .NET Framework C# compiler was not found at {compiler}")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "launcher.cs"
        code = (HERE / "launcher.cs").read_text(encoding="utf-8").replace("@VERSION@", version)
        source.write_text(code, encoding="utf-8")
        subprocess.run(
            [
                str(compiler),
                "/nologo",
                "/target:winexe",
                "/platform:x64",
                "/reference:System.Windows.Forms.dll",
                f"/win32icon:{PACKAGE / 'gui' / 'assets' / 'icon.ico'}",
                f"/out:{output}",
                str(source),
            ],
            check=True,
        )


def main() -> None:
    if sys.platform != "win32" or sys.maxsize < 2**32:
        sys.exit("Build this on 64-bit Windows with 64-bit Python.")
    version = re.search(r'__version__ = "(.+?)"', (PACKAGE / "__init__.py").read_text("utf-8")).group(1)

    folder = DIST / "Retail Measure"
    if folder.exists():
        shutil.rmtree(folder)
    print("Copying Python...")
    copy_python(folder / "app")
    print("Copying packages...")
    copy_packages(folder / "app")
    print("Compiling the launcher...")
    compile_launcher(folder / "Retail Measure.exe", version)
    shutil.copy2(HERE / "READ ME FIRST.txt", folder)

    print("Compressing...")
    archive = shutil.make_archive(
        str(DIST / f"RetailMeasure-{version}-windows-x64"), "zip", DIST, folder.name
    )
    print(f"App: {folder / 'Retail Measure.exe'}")
    print(f"Zip: {archive} ({Path(archive).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
