from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_python_sources_use_the_canonical_package_namespace() -> None:
    source_roots = (ROOT / "archive_manager", ROOT / "tests")
    for source_root in source_roots:
        for path in source_root.rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            assert "from " + "comicsmith" not in source
            assert "import " + "comicsmith" not in source
            assert "COMIC" + "SMITH_" not in source


def test_docker_entrypoint_uses_the_canonical_package_namespace() -> None:
    dockerfile = (ROOT.parent / "Dockerfile").read_text(encoding="utf-8")
    assert "archive_manager.main:app" in dockerfile
    assert "comicsmith" + ".main:app" not in dockerfile
