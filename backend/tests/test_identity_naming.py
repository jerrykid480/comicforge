import json
from pathlib import Path

from archive_manager.product_identity import PRODUCT_NAME, PRODUCT_SHORT_NAME


ROOT = Path(__file__).resolve().parents[1]
BRANDING_PATH = ROOT.parent / "branding.json"


def test_branding_json_is_valid_and_has_the_required_format() -> None:
    branding = json.loads(BRANDING_PATH.read_text(encoding="utf-8"))

    assert isinstance(branding, dict)
    assert set(branding) == {"product_name", "product_short_name"}
    assert all(
        isinstance(value, str) and value.strip()
        for value in branding.values()
    )
    assert PRODUCT_NAME == branding["product_name"].strip()
    assert PRODUCT_SHORT_NAME == branding["product_short_name"].strip()


def test_python_sources_use_the_canonical_package_namespace() -> None:
    source_roots = (ROOT / "archive_manager", ROOT / "tests")
    for source_root in source_roots:
        for path in source_root.rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            assert "from " + "comicsmith" not in source
            assert "import " + "comicsmith" not in source
            assert "COMIC" + "SMITH_" not in source


def test_docker_entrypoint_uses_the_canonical_package_namespace_and_branding() -> None:
    dockerfile = (ROOT.parent / "Dockerfile").read_text(encoding="utf-8")
    assert "archive_manager.main:app" in dockerfile
    assert "comicsmith" + ".main:app" not in dockerfile
    assert "COPY branding.json ./branding.json" in dockerfile
