"""
Build the wheels of liblsl (the native LSL library) for Android.

pylsl does not provide liblsl for Android. Briefcase installs the wheels created here, in the "wheels"
directory. This script is only needed to change the version of liblsl. It needs git, CMake, Ninja and the
Android NDK (version 28 or later, for the devices with 16 KB memory pages):

    python build_liblsl.py path/to/android-ndk
"""
import base64
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

VERSION = "1.17.7"
MIN_API = 24  # the minimum Android version supported by Briefcase
ABIS = ["arm64-v8a", "x86_64"]
WHEELS = Path(__file__).resolve().parent / "wheels"


def build_library(ndk: Path, source: Path, build: Path, abi: str) -> bytes:
    """
    :return: the content of liblsl.so
    """
    subprocess.run([
        "cmake", "-G", "Ninja", "-S", source, "-B", build,
        f"-DCMAKE_TOOLCHAIN_FILE={ndk / 'build/cmake/android.toolchain.cmake'}",
        f"-DANDROID_ABI={abi}",
        f"-DANDROID_PLATFORM=android-{MIN_API}",
        "-DANDROID_STL=c++_static",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_SHARED_LINKER_FLAGS=-s",
        "-DLSL_UNIXFOLDERS=ON",
        "-DLSL_TOOLS=OFF",
    ], check=True)
    subprocess.run(["cmake", "--build", build, "--target", "lsl"], check=True)
    return next(build.rglob("liblsl.so")).read_bytes()


def create_wheel(library: bytes, licence: bytes, abi: str) -> Path:
    """
    Create a wheel with the layout expected by Chaquopy, which finds the libraries in chaquopy/lib
    """
    dist_info = f"chaquopy_liblsl-{VERSION}.dist-info"
    tag = f"py3-none-android_{MIN_API}_{abi.replace('-', '_')}"
    files = {
        "chaquopy/lib/liblsl.so": library,
        f"{dist_info}/LICENSE": licence,
        f"{dist_info}/METADATA": f"Metadata-Version: 2.1\nName: chaquopy-liblsl\nVersion: {VERSION}\n".encode(),
        f"{dist_info}/WHEEL": f"Wheel-Version: 1.0\nGenerator: build_liblsl.py\nRoot-Is-Purelib: false\nTag: {tag}\n".encode(),
    }
    record = ""
    for name, content in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=").decode()
        record += f"{name},sha256={digest},{len(content)}\n"
    files[f"{dist_info}/RECORD"] = f"{record}{dist_info}/RECORD,,\n".encode()

    path = WHEELS / f"chaquopy_liblsl-{VERSION}-{tag}.whl"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as wheel:
        for name, content in files.items():
            wheel.writestr(name, content)
    return path


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    ndk = Path(sys.argv[1]).resolve()
    WHEELS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "liblsl"
        subprocess.run(["git", "clone", "--depth", "1", "--branch", f"v{VERSION}",
                        "https://github.com/sccn/liblsl", source], check=True)
        for abi in ABIS:
            library = build_library(ndk, source, Path(directory) / abi, abi)
            print(create_wheel(library, (source / "LICENSE").read_bytes(), abi))


if __name__ == "__main__":
    main()
