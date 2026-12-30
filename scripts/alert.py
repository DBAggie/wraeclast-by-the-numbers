"""Run by the daily update on GitHub, at its end. Keeps one open issue that says what needs attention, and closes it once nothing does.

Usage:  python scripts/alert.py <report.md> <success or failure>
"""
import json, os, subprocess, sys
from pathlib import Path
TITLE = "The daily update needs a look"; REPO = os.environ["GITHUB_REPOSITORY"]; run = f"https://github.com/{REPO}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
gh = lambda *a, text=None: subprocess.run(["gh", *a, "-R", REPO], input=text, capture_output=True, text=True, check=True).stdout
p, ok = Path(sys.argv[1]), sys.argv[2] == "success"; report = p.read_text(encoding="utf-8").strip() if p.exists() else None
if ok and report is None: sys.exit()          # only pages were built, nothing was checked
if not ok and "was held" not in (report or ""): report = "**The update stopped because a step failed. The site still shows the data from before.**\n\nIt tries again tomorrow morning. If a source was down, that is all it needs." + (f"\n\n{report}" if report else "")
now = next((i for i in json.loads(gh("issue", "list", "--state", "open", "--limit", "100", "--json", "number,title,body")) if i["title"] == TITLE), None)
if not report:
    if now: gh("issue", "close", str(now["number"]), "--comment", f"Solved. The last update went through, and nothing needs a look. [That run]({run})")
elif not now: print(gh("issue", "create", "--title", TITLE, "--body-file", "-", text=f"{report}\n\n[The run with all details]({run})"))
elif now["body"].split("\n\n[The run")[0].replace("\r", "") != report:
    gh("issue", "edit", str(now["number"]), "--body-file", "-", text=f"{report}\n\n[The run with all details]({run})"); gh("issue", "comment", str(now["number"]), "--body-file", "-", text=f"This changed today:\n\n{report}")
