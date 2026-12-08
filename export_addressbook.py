#!/usr/bin/env python3
"""Export Rustdesk addressbook information to JSON.

Usage (from the project root, where manage.py lives):

    # Export every user's addressbook to addressbook.json
    python export_addressbook.py

    # Export only one user's addressbook (by uid)
    python export_addressbook.py --uid 12345678 --output my_addressbook.json

    # Compact JSON (no indentation)
    python export_addressbook.py --compact

The output JSON looks like:

{
  "exported_at": "2026-10-19T12:00:00Z",
  "users": [
    {
      "uid": "12345678",
      "peers": [
        {
          "id": "ABCDEF12",
          "username": "bryan",
          "hostname": "DESKTOP-XYZ",
          "alias": "My Laptop",
          "platform": "windows",
          "tags": ["work", "personal"],
          "hash": "",
          "ip": ""
        }
      ],
      "tags": [
        {"tag_name": "work", "tag_color": "1"},
        {"tag_name": "personal", "tag_color": "2"}
      ]
    }
  ]
}
"""

import argparse
import json
import os
import sys
from datetime import datetime

# Make sure the project root (where manage.py lives) is on sys.path and that
# Django settings can be found.
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rustdesk_server_api.settings")

import django  # noqa: E402  (needs PROJECT_ROOT on path first)

django.setup()

from django.utils import timezone
from api.models import RustDeskPeer, RustDeskTag  # noqa: E402


def isoformat_or_none(value):
    """Serialize a datetime/date value to an ISO-8601 string, or None."""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def export_addressbook(uid=None, output="addressbook.json", compact=False, pretty=True):
    """Query peers/tags and write them to a JSON file.

    Args:
        uid: Optional user id to filter by. If None, all users are exported.
        output: Destination file path.
        compact: If True, write single-line JSON (overrides pretty).
        pretty: If True, indent the JSON for readability.
    """
    # Build the per-user addressbook entries.
    users_data = []

    # Distinct uids that have peers or tags.
    peer_uids = set(
        RustDeskPeer.objects.all()
        .values_list("uid", flat=True)
        .distinct()
    )
    tag_uids = set(
        RustDeskTag.objects.all()
        .values_list("uid", flat=True)
        .distinct()
    )
    all_uids = sorted(peer_uids | tag_uids)

    if uid is not None:
        all_uids = [u for u in all_uids if u == uid]

    for user_uid in all_uids:
        peers_qs = RustDeskPeer.objects.filter(uid=user_uid)
        peers = []
        for peer in peers_qs:
            peers.append(
                {
                    "id": peer.rid,
                    "username": peer.username,
                    "hostname": peer.hostname,
                    "alias": peer.alias,
                    "platform": peer.platform,
                    "tags": [t for t in peer.tags.split(",") if t],
                    "hash": peer.rhash,
                    "ip": peer.ip,
                }
            )

        tags_qs = RustDeskTag.objects.filter(uid=user_uid)
        tags = [
            {"tag_name": tag.tag_name, "tag_color": tag.tag_color}
            for tag in tags_qs
        ]

        users_data.append(
            {
                "uid": user_uid,
                "peer_count": len(peers),
                "tag_count": len(tags),
                "peers": peers,
                "tags": tags,
            }
        )

    payload = {
        "exported_at": isoformat_or_none(timezone.now()),
        "user_count": len(users_data),
        "users": users_data,
    }

    indent = None if compact else (2 if pretty else None)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=indent)

    return payload


def main():
    parser = argparse.ArgumentParser(
        description="Export Rustdesk addressbook information to JSON."
    )
    parser.add_argument(
        "--uid",
        type=str,
        default=None,
        help="Only export the addressbook for this user id (uid). "
             "If omitted, all users are exported.",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="addressbook.json",
        help="Output JSON file path (default: addressbook.json).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Write compact single-line JSON instead of pretty-printed.",
    )
    args = parser.parse_args()

    result = export_addressbook(
        uid=args.uid,
        output=args.output,
        compact=args.compact,
    )

    print(f"Exported {result['user_count']} user(s) to {args.output}")


if __name__ == "__main__":
    main()
