import shutil
from pathlib import Path


ROOT = Path(__file__).parent
STATIC_SOURCE = ROOT / "app" / "static"
STATIC_DESTINATION = ROOT / "public" / "static"


def main():
    shutil.copytree(
        STATIC_SOURCE,
        STATIC_DESTINATION,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("uploads"),
    )
    print("Copied static assets to public/static for Vercel.")


if __name__ == "__main__":
    main()
