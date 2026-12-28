"""Run the macro selection code directly from an unmodified QMK checkout.
Usage: python repro_macro.py QMK_ROOT OUT_DIR zig cc
       python repro_macro.py QMK_ROOT OUT_DIR gcc
No hardware is accessed. The NVM and keyboard sink are simulated.
"""
from pathlib import Path
import sys, hashlib, subprocess, os
root, out = Path(sys.argv[1]),Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
src = root / "quantum" / "dynamic_keymap.c"
code = src.read_text("utf-8")
# Copy the actual reader and sender, without rewriting their implementation.
a=code.index("static uint8_t dynamic_keymap_read_byte(")
b=code.index("void dynamic_keymap_macro_reset(",a)
c=code.index("void dynamic_keymap_macro_send(",b)
end=code.index("\n}",c)+2
print("QMK dynamic_keymap.c SHA-256",hashlib.sha256(src.read_bytes()).hexdigest(),flush=True)
test=r"""
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define DYNAMIC_KEYMAP_MACRO_DELAY 4
#define DYNAMIC_KEYMAP_MACRO_COUNT 16
static uint8_t nvm[128];
static char got[17];
static unsigned n;
static uint32_t nvm_dynamic_keymap_macro_size(void) {return sizeof nvm;}
static void nvm_dynamic_keymap_macro_read_buffer(unsigned offset,unsigned len,uint8_t *dst){
    assert(offset+len<=sizeof nvm); memcpy(dst,nvm+offset,len);
}
static void send_string_with_delay_impl(char (*get)(void *),void *ctx,uint8_t delay){
    (void)delay;
    char v;
    while((v=get(ctx))){assert(n<16);got[n++]=v;}
}
""" + code[a:b]+code[c:end]+r"""
int main(void) {
    for(unsigned k=0;k<16;k++) nvm[2*k]='A'+k;
    for(unsigned k=0;k<16;k++) dynamic_keymap_macro_send(k);
    puts("expected ABCDEFGHIJKLMNOP");
    printf("received %s\n",got);
    if(!strcmp(got,"AAAAAAAAAAAAAAAA")){puts("REPRODUCED - all macro IDs select slot 0");return 0;}
    if(!strcmp(got,"ABCDEFGHIJKLMNOP")){puts("UPSTREAM FIXED - reconsider the workaround");return 0;}
    return 1;
}
"""
(out/"repro.c").write_text(test,encoding="utf8")
name="repro.exe" if os.name=="nt" else "repro"
subprocess.run([*sys.argv[3:],"-std=c11","-o", name,"repro.c"],cwd=out,check=True)
subprocess.run([str((out/name).resolve())],cwd=out,check=True)
