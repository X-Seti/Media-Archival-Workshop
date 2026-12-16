#!/usr/bin/env python3
#this belongs in apps/app_info.py - Version: 2
# X-Seti - December16 2026 - Media Archival Workshop - App constants

"""
App constants - change App_name here and every title follows.
"""

##Methods list -
# get_full_build

App_name = "Media Archival Workshop"
App_desc = "Tool for media archival and preservation"
App_build = "December 16 2026"
App_build_num = "Build 1"
App_auth = "X-Seti"


def get_full_build() -> str: #vers 1
    """Build string shown in titles and dialogs."""
    return App_build_num
