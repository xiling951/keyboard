"""Build desktop regressions using the exact firmware sources and simulated hardware.
Usage: python tests/run_host.py [ZIG_EXECUTABLE] [EMPTY_BUILD_DIR].
"""
from pathlib import Path
import sys,tempfile,shutil,subprocess,os
tests=Path(__file__).resolve().parent
root=tests.parent
zig=sys.argv[1] if len(sys.argv)>1 else "zig"
t=tempfile.TemporaryDirectory(dir=sys.argv[2] if len(sys.argv)>2 else None)
work=Path(t.name)
for folder in [root/"qmk"/"keyboards"/"shiguang"/"sg12l",root/"ble"/"src",tests]:
    for p in folder.iterdir():
        if p.suffix in ('.h','.c','.cpp'):shutil.copyfile(p,work/p.name)
for stub in ['hal.h','rgb_matrix_drivers.h','via.h','ws2812.h','usb_device_state.h',
             'bluetooth.h','connection.h','uart.h','host.h','dynamic_keymap.h',
             'Arduino.h','NimBLEDevice.h','NimBLEHIDDevice.h','driver/gpio.h','esp_sleep.h','hal/usb_serial_jtag_ll.h']:
    (work/stub).parent.mkdir(exist_ok=True);(work/stub).touch()
for file,compiler in [('test_qmk.c',['cc','-std=c11']),('test_ble.cpp',['c++','-std=c++11','-nostdlib++','-fno-rtti','-fno-exceptions'])]:
    exe='test.exe' if os.name=='nt' else 'test'
    subprocess.run([zig,*compiler,'-I.','-O0','-o',exe,file],cwd=work,check=True)
    subprocess.run([str(work/exe)],cwd=work,check=True)
subprocess.run([zig,'cc','-std=c11','-I.','-O0','-c','integration_u1.c','-o','u1.o'],cwd=work,check=True)
subprocess.run([zig,'c++','-std=c++11','-nostdlib++','-fno-rtti','-fno-exceptions','-I.','-O0',
                'integration_u3.cpp','u1.o','-o',exe],cwd=work,check=True)
subprocess.run([str(work/exe)],cwd=work,check=True)
t.cleanup()
