import re
import sys
from pathlib import Path

PATTERN = re.compile(r"<<<FILE:\s*(.+?)\s*>>>\r?\n(.*?)<<<END>>>", re.S)


def main():
    if len(sys.argv) != 2:
        print("Usage: python unpack.py <bundle_file>")
        sys.exit(1)

    bundle = Path(sys.argv[1])
    if not bundle.is_file():
        print(f"Bundle not found: {bundle}")
        sys.exit(1)

    root = Path.cwd().resolve()
    text = bundle.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    matches = PATTERN.findall(text)
    if not matches:
        print("No files found in bundle.")
        sys.exit(1)

    for rel_path, content in matches:
        rel_path = rel_path.strip().replace("\\", "/")
        target = (root / rel_path).resolve()
        if root not in target.parents:
            print(f"Skipped unsafe path: {rel_path}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        body = content.rstrip("\n")
        body = body + "\n" if body.strip() else ""
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(body)
        print(f"wrote {rel_path}")

    print(f"Done: {len(matches)} files written.")


if __name__ == "__main__":
    main()