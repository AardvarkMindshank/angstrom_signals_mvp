"""📖 Puts the Help screenshots (video/help_shots.js) in storage: briefings/help/shots/<id>_<theme>_<device>.jpg."""
import os
import sys
import time

from supabase import create_client


def main(folder: str) -> int:
    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    n = 0
    for name in sorted(os.listdir(folder)):
        if name.endswith(".jpg"):
            with open(os.path.join(folder, name), "rb") as fh:
                data = fh.read()
            for attempt in range(4):              # storage sometimes answers with a passing error page: try again
                try:
                    db.storage.from_("briefings").upload(f"help/shots/{name}", data,
                                                         {"content-type": "image/jpeg", "upsert": "true", "cache-control": "3600"})
                    n += 1
                    break
                except Exception as e:  # noqa: BLE001
                    if attempt == 3:
                        print(f"upload failed: {name}: {str(e)[:80]}")
                    time.sleep(5 * (attempt + 1))
    print(f"help shots uploaded: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "out/help_shots"))
