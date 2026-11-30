"""Build the self-contained career source handoff; no fighter/model assets included."""
import hashlib
import io
from pathlib import Path
import tarfile
import gzip

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Assets/BoxingRPG/Career"
OUTPUT = ROOT / "Downloads/TNG-Career-Reboot.unitypackage"


def build():
    files = sorted(p for p in SOURCE.rglob("*") if p.is_file() and p.suffix in {".cs", ".md"})
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            guid = hashlib.md5(("tng-career-reboot-v1/" + relative).encode()).hexdigest()
            importer = "MonoImporter:\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n" if path.suffix == ".cs" else "DefaultImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n"
            contents = {
                "asset": path.read_bytes(),
                "pathname": relative.encode(),
                "asset.meta": ("fileFormatVersion: 2\nguid: " + guid + "\n" + importer).encode(),
            }
            for name, data in contents.items():
                info = tarfile.TarInfo(guid + "/" + name)
                info.size = len(data)
                info.mode = 0o644
                archive.addfile(info, io.BytesIO(data))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(gzip.compress(stream.getvalue(), mtime=0))
    with tarfile.open(OUTPUT, "r:gz") as archive:
        assert len(archive.getmembers()) == len(files) * 3
        for entry in archive.getmembers():
            if entry.name.endswith("/pathname"):
                relative = archive.extractfile(entry).read().decode()
                guid = entry.name.split("/")[0]
                assert archive.extractfile(guid + "/asset").read() == (ROOT / relative).read_bytes()
    print(f"Verified {len(files)} source/doc assets, {OUTPUT.stat().st_size} bytes: {OUTPUT}")


if __name__ == "__main__":
    build()
