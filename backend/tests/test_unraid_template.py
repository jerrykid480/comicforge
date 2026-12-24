import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from generate_unraid_template import build_template


def test_unraid_template_uses_repository_name_for_image_and_appdata() -> None:
    root = build_template("owner/comicforge", "dockeruser")

    assert root.findtext("Name") == "comicforge"
    assert root.findtext("Repository") == "dockeruser/comicforge:latest"
    appdata = next(
        item for item in root.findall("Config")
        if item.attrib.get("Target") == "/app/data"
    )
    assert appdata.attrib["Default"] == "/mnt/user/appdata/comicforge"
    assert "Auto Run history" in appdata.attrib["Description"]


def test_unraid_template_does_not_embed_old_appdata_folder() -> None:
    root = build_template("owner/new-project", "dockeruser")
    serialized = ET.tostring(root, encoding="unicode")

    assert "/mnt/user/appdata/new-project" in serialized
    assert "/mnt/user/appdata/archive-manager" not in serialized
    assert 'Target="/config"' not in serialized


def test_unraid_template_rejects_invalid_repository_names() -> None:
    try:
        build_template("owner/../unsafe", "dockeruser")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid repository name should be rejected.")
