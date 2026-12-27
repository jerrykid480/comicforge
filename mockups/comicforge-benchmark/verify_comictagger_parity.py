"""Check that ComicForge and ComicTagger produce identical hashes.
usage: python verify_comictagger_parity.py <comicforge_input_dir> <comictagger_checkout>"""
import importlib.util, sys
from pathlib import Path
from PIL import Image


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


src, ct = Path(sys.argv[1]), Path(sys.argv[2])
cf = load("cover_hash", src / "cover_hash.py")
hasher = load("imagehasher", ct / "comictaggerlib" / "imagehasher.py").ImageHasher
files = [src / "cover-lightbox.jpg", *sorted((src / "cover-test-set").glob("cover-*.jpg"))]
bad = []
for f in files:
    a = cf.compute_cover_hashes(f.read_bytes())
    h = hasher(image=Image.open(f).convert("RGB"))
    if (a.average_hash, a.difference_hash, a.perceptual_hash) != (
            h.average_hash(), h.difference_hash(), h.perception_hash()):
        bad.append(f.name)
print(f"{len(files) - len(bad)}/{len(files)} images identical; differing: {bad}")
