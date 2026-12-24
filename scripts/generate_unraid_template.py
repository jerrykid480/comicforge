#!/usr/bin/env python3
"""Generate an Unraid Docker template using the current GitHub repository name."""

from __future__ import annotations

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path


_REPOSITORY_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


def build_template(repository: str, dockerhub_username: str) -> ET.Element:
    if "/" not in repository:
        raise ValueError("Repository must be in owner/name form.")
    owner, name = repository.split("/", 1)
    if not owner or not _REPOSITORY_NAME.fullmatch(name):
        raise ValueError("Repository name contains unsupported characters.")
    if not _REPOSITORY_NAME.fullmatch(dockerhub_username):
        raise ValueError("Docker Hub username contains unsupported characters.")

    container = ET.Element("Container", {"version": "2"})
    fields = {
        "Name": name,
        "Repository": f"{dockerhub_username}/{name}:latest",
        "Registry": f"https://hub.docker.com/r/{dockerhub_username}/{name}",
        "Network": "bridge",
        "WebUI": "http://[IP]:[PORT:8000]",
        "Shell": "",
        "Privileged": "false",
        "Support": f"https://github.com/{repository}",
        "Project": f"https://github.com/{repository}",
        "Overview": "Comic archive inspection, identification, and metadata editing.",
        "Category": "MediaApp:Books",
        "ExtraParams": "",
        "PostArgs": "",
        "CPUset": "",
        "DateInstalled": "",
        "DonateText": "",
        "DonateLink": "",
    }
    for tag, value in fields.items():
        ET.SubElement(container, tag).text = value

    configs = (
        {
            "Name": "Web interface",
            "Target": "8000",
            "Default": "8000",
            "Mode": "tcp",
            "Description": "ComicForge web interface",
            "Type": "Port",
        },
        {
            "Name": "Comics library",
            "Target": "/comics",
            "Default": "/mnt/user/Comics",
            "Mode": "rw",
            "Description": "Folder containing your comic archives",
            "Type": "Path",
        },
        {
            "Name": "Application data",
            "Target": "/app/data",
            "Default": f"/mnt/user/appdata/{name}",
            "Mode": "rw",
            "Description": "Persistent ComicForge settings, cache, and Auto Run history",
            "Type": "Path",
        },
        {
            "Name": "ComicVine API key",
            "Target": "COMIC_VINE_API_KEY",
            "Default": "",
            "Mode": "",
            "Description": "Optional API key for ComicVine search and identification",
            "Type": "Variable",
        },
        {
            "Name": "Process user ID",
            "Target": "PUID",
            "Default": "99",
            "Mode": "",
            "Description": "User ID used by ComicForge (Unraid default: nobody, 99)",
            "Type": "Variable",
        },
        {
            "Name": "Process group ID",
            "Target": "PGID",
            "Default": "100",
            "Mode": "",
            "Description": "Group ID used by ComicForge (Unraid default: users, 100)",
            "Type": "Variable",
        },
        {
            "Name": "File creation mask",
            "Target": "UMASK",
            "Default": "002",
            "Mode": "",
            "Description": "Default permissions for files and directories created by ComicForge",
            "Type": "Variable",
        },
    )
    for config in configs:
        ET.SubElement(
            container,
            "Config",
            {
                **config,
                "Display": "always",
                "Required": "true" if config["Name"] != "ComicVine API key" else "false",
            },
        )
    return container


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True, help="GitHub owner/repository")
    parser.add_argument("--dockerhub-username", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    root = build_template(args.repository, args.dockerhub_username)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(args.output, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
