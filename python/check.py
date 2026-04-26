import psutil

print("=" * 55)
print("  vibe'n — process scanner")
print("  Make sure your game is already open and running.")
print("=" * 55)
print()

search = input("Type part of the game name to filter (or press Enter to list ALL): ").strip().lower()
print()

matches = []

for proc in psutil.process_iter(attrs=["name", "exe", "status"]):
    try:
        name = proc.info["name"]

        # If user typed something, only show processes whose name
        # contains that text. Otherwise show everything.
        if search and search not in name.lower():
            continue

        # Skip obvious Windows system noise to keep the list readable
        if not search:
            boring = ["svchost", "Runtime", "System", "csrss", "smss",
                      "lsass", "winlogon", "dwm", "conhost", "fontdrvhost",
                      "SearchHost", "ShellExperienceHost", "StartMenuExperienceHost"]
            if any(b.lower() in name.lower() for b in boring):
                continue

        matches.append(name)

    except (psutil.NoSuchProcess, psutil.AccessDenied):
        continue

if not matches:
    print("Nothing found. Is the game actually open?")
else:
    print(f"Found {len(matches)} process(es):\n")
    for name in sorted(set(matches)):
        print(f'    "{name}"')

print()
print("Copy the exact name (with quotes) into game_database.py")