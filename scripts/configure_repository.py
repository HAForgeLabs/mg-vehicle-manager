"""Fill repository-specific Home Assistant metadata before publication."""
import argparse
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repository", help="Exact GitHub owner/repository, or https://github.com/owner/repository")
parser.add_argument("--codeowner", required=True, action="append", help="GitHub maintainer handle, e.g. @example; repeat for additional maintainers")
args = parser.parse_args()
slug = args.repository.removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", slug):
    parser.error("Pass a valid GitHub owner/repository")
if any(not re.fullmatch(r"@[A-Za-z0-9][A-Za-z0-9-]*", x) for x in args.codeowner):
    parser.error("Each codeowner must be an actual GitHub @handle")
root = Path(__file__).resolve().parents[1]
path = root / "custom_components/mg_vehicle_manager/manifest.json"
manifest = json.loads(path.read_text())
url = f"https://github.com/{slug}"
manifest.update(documentation=url, issue_tracker=url + "/issues", codeowners=args.codeowner)
# Keep domain and name first; sort the remaining manifest keys for hassfest.
manifest = {k: manifest[k] for k in ["domain", "name"] + sorted(set(manifest) - {"domain", "name"})}
path.write_text(json.dumps(manifest, indent=2) + "\n")
print("Repository metadata updated:", url)
print("Create the repository and verify the maintainer handles before publishing.")
