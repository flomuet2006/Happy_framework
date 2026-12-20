import re
import sys

with open("happy.py", encoding="utf-8") as f:
    m = re.search(r'VERSION_JARVIS\s*=\s*"([^"]+)"', f.read())
if not m:
    sys.exit(1)
print(".".join(m.group(1).split(".")[:2]))      # version affichée ; le correctif reste interne
