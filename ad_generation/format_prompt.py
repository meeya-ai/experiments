import json
import re
import sys
import argparse


def main():
    parser = argparse.ArgumentParser(
        description="Process markdown input and apply a role-based transformation."
    )
    parser.add_argument(
        "--role",
        required=True,
        help="Role to apply to the content (e.g., user, system, assistant).",
    )
    args = parser.parse_args()

    # Read from stdin
    content = sys.stdin.read()
    obj = {"role": args.role, "content": content}

    # Print the result with role
    print(json.dumps(obj))


if __name__ == "__main__":
    main()
