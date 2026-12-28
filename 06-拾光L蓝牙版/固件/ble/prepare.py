"""Install only the verified NimBLE-Arduino 2.4.0 source inside this project."""
from pathlib import Path
import io, urllib.request, hashlib, zipfile,sys
lib=Path(__file__).resolve().parent/"lib"/"NimBLE-Arduino"
url="https://codeload.github.com/h2zero/NimBLE-Arduino/zip/refs/tags/2.4.0"
sha="2b4cc3a6831b815a9cd2e394c9a27fc1a2f9e7fff367cdf148e522ec5e84495b"
blob=Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen(url,timeout=100).read()
if hashlib.sha256(blob).hexdigest()!=sha:raise ValueError("Unexpected NimBLE archive hash. No files written.")
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    for item in z.infolist():
        if item.is_dir():continue
        rel=item.filename.split("/",1)[1]
        if not(rel.startswith("src/") or rel in ["LICENSE","library.json","library.properties"]):continue
        out=(lib/rel).resolve()
        if not out.is_relative_to(lib.resolve()):raise ValueError("Unsafe archive path")
        if out.exists() and out.read_bytes()!=z.read(item):raise ValueError("Local modifications: "+str(out))
        out.parent.mkdir(parents=True,exist_ok=True)
        if not out.exists():out.write_bytes(z.read(item))
print("Verified NimBLE-Arduino 2.4.0 in",lib)
