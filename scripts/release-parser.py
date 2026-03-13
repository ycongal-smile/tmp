#!/usr/bin/env python3

import json
import re
import semver
import sys

from git import Repo

GIT_REPO = sys.argv[1]

print(f"Reading tag information in {GIT_REPO}")

SUPPORTED_RELEASES = {
     "yocto-4.0": "LTS until Apr. 2026",
     "yocto-5.0": "LTS until Apr. 2028",
     "yocto-5.3": "Stable Release until May 2026",
}

CURRENT_ACTIVE_DEV_CODENAME = "Wrynose"
CURRENT_ACTIVE_DEV_VERSION = "6.0"
CURRENT_ACTIVE_DEV_MAINTAINER = "Richard Purdie <richard.purdie@linuxfoundation.org>"
CURRENT_STABLE_BRANCH = "5.3"
CURRENT_STABLE_MAINTAINER = "Yoann Congal <yoann.congal@smile.fr>"

repo = Repo(GIT_REPO)

def get_git_tags():
    tagmap = {}
    for t in repo.tags:
        tagmap.setdefault(repo.commit(t), []).append(t)

    def convert_name(tag):
        tags = tagmap[tag.commit]
        for t in tags:
            if "yocto" not in t.name and ".rc" not in t.name:
                return "".join(filter(str.isalpha, t.name)).capitalize()
        return "BranchMissing"

    tags = list(filter(lambda e: "yocto" in e.name, repo.tags))

    # Collect tag information into a list of dictionaries
    tag_list = []
    branches = sorted(set([tag.name[:9] for tag in tags]))

    odd_commit_strings = ["rc", "final", "docs"]
    for branch in branches:
        tags = list(
            filter(
                lambda e: branch in e.name
                and not any(x in e.name for x in odd_commit_strings),
                repo.tags,
            )
        )

        def parse(tag):
            try:
                return semver.VersionInfo.parse(tag)
            except:
                return semver.VersionInfo.parse(tag + ".0")

        tag_names = [parse(re.sub(r"yocto-", "", e.name)) for e in tags]
        tag_strings = sorted([re.sub(r"yocto-", "", e.name) for e in tags],
                             key=lambda x: [int(y) for y in x.split('.')])

        if len(tag_names) == 1:
            latest_tag = repo.tags[
                "yocto-{}.{}".format(tag_names[0].major, tag_names[0].minor)
            ]
        else:
            latest_tag = repo.tags["yocto-{}".format(max(tag_names))]

        download = ""
        release_notes = ""
        # Only calculate for releases after standard tagging begain in yocto-1.4.1
        if (
            tags[-1].commit.committed_datetime
            >= repo.commit(
                "f056d4fd95d45c53a89c893419eab0537c7e1ffd"
            ).committed_datetime
        ):
            download = "https://downloads.yoctoproject.org/releases/yocto/{}".format(
                latest_tag.name
            )
            release_notes = "https://downloads.yoctoproject.org/releases/yocto/{}/RELEASENOTES".format(
                latest_tag.name
            )
        else:
            download = ""
            release_notes = ""

        status = SUPPORTED_RELEASES.get(branch, "EOL")
        maintainer = CURRENT_STABLE_MAINTAINER if branch in SUPPORTED_RELEASES else "N/A"

        # Create a dictionary for the series entry
        tag_dict = {
            "series_version": re.sub(r"[^\d\.]", "", tags[0].name),
            "original_release_date": tags[0].commit.committed_datetime.isoformat(),
            "latest_release_date": latest_tag.commit.committed_datetime.isoformat(),
            "release_codename": convert_name(latest_tag),
            "latest_tag": str(max(tag_names)),
            "releases": tag_strings,
            "status": status,
            "download": download,
            "release_notes": release_notes,
            "maintainer": maintainer
        }
        tag_list.append(tag_dict)

    return tag_list


# Usage
tags = sorted(get_git_tags(), key=lambda x: x["original_release_date"], reverse=False)

tags.append(
    {
        "series_version": CURRENT_ACTIVE_DEV_VERSION,
        "original_release_date": "",
        "latest_release_date": "",
        "release_codename": CURRENT_ACTIVE_DEV_CODENAME,
        "latest_tag": "",
        "releases" : list(e.name for e in filter(lambda e: e.name.startswith(CURRENT_ACTIVE_DEV_VERSION), repo.tags)),
        "status": "Active Development",
        "download": "",
        "maintainer": CURRENT_ACTIVE_DEV_MAINTAINER,
    }
)

tags.reverse()

for tag in tags:
    if tag["status"] == "EOL":
        tag["series"] = "previous"
    else:
        tag["series"] = "current"


with open("releases.json", "w") as file:
    json.dump(tags, file)
