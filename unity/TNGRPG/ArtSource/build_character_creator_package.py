"""Create a deterministic Unity package containing only character creation source."""
import gzip
import hashlib
import io
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "Runtime/FighterProfile.cs",
    "Runtime/CharacterCreator.cs",
    "Editor/CharacterCreatorBuilder.cs",
    "Editor/FighterProfileChecks.cs",
    "CHARACTER_CREATION.md",
]
OUTPUT = ROOT / "Downloads/TNG-Character-Creator.unitypackage"


def build():
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for suffix in FILES:
            relative = "Assets/BoxingRPG/Career/" + suffix
            guid = hashlib.md5(("tng-career-reboot-v1/" + relative).encode()).hexdigest()
            importer = "MonoImporter:\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n" if suffix.endswith(".cs") else "DefaultImporter:\n  externalObjects: {}\n"
            for name, data in {
                "asset": (ROOT / relative).read_bytes(),
                "pathname": relative.encode(),
                "asset.meta": ("fileFormatVersion: 2\nguid: " + guid + "\n" + importer).encode(),
            }.items():
                entry = tarfile.TarInfo(guid + "/" + name)
                entry.size = len(data); entry.mode = 0o644
                archive.addfile(entry, io.BytesIO(data))
    OUTPUT.write_bytes(gzip.compress(stream.getvalue(), mtime=0))
    with tarfile.open(OUTPUT, "r:gz") as archive:
        assert len(archive.getmembers()) == len(FILES) * 3
        for entry in archive.getmembers():
            if entry.name.endswith("/pathname"):
                relative = archive.extractfile(entry).read().decode()
                assert archive.extractfile(entry.name.split("/")[0] + "/asset").read() == (ROOT / relative).read_bytes()
    print(f"Verified {len(FILES)} assets, {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    build()
