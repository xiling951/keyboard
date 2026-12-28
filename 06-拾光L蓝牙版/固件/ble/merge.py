"""Build U3 installation images from a completed PlatformIO project. No device access.
Run in the Python environment used by PlatformIO. This writes only to .pio/build/sg12l_c3/.
"""
import os,sys,subprocess,shutil
from pathlib import Path
home=Path(os.environ.get("PLATFORMIO_CORE_DIR",Path.home()/".platformio"))
b=Path(__file__).resolve().parent/".pio"/"build"/"sg12l_c3"
e=home/"packages"/"tool-esptoolpy"/"esptool.py"
ota=home/"packages"/"framework-arduinoespressif32"/"tools"/"partitions"/"boot_app0.bin"
app=b/"firmware.bin"
full=b/"SG12L-U3-full-0x000000.bin"
for p in [e,ota,b/"bootloader.bin",b/"partitions.bin",app]:
    if not p.is_file():raise SystemExit(f"Missing {p}. Check platformio run and PLATFORMIO_CORE_DIR.")
def run(*args):subprocess.run([sys.executable,e,"--chip","esp32c3",*args],check=True)
run("merge_bin","-o",full,"0x0",b/"bootloader.bin","0x8000",b/"partitions.bin",
    "0xe000",ota,"0x10000",app)
run("image_info",app)
if full.read_bytes()[0x10000:]!=app.read_bytes():raise RuntimeError("App copy mismatch")
shutil.copyfile(app,b/"SG12L-U3-app-0x010000.bin")
print("Built full installation and application-only images in",b)
