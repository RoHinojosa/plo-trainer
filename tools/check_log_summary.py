"""Try the 'summarize a solver log' job on 20 slices of a real log.
Usable = a short direct answer (not the model thinking aloud), every number grounded in the log, and the right last deal count."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from local import ask, grounded

lines = [l for l in Path(sys.argv[1]).read_text().splitlines() if "batch" in l]
step = (len(lines) - 12) // 19
ok = 0
for i in range(20):
    chunk = lines[i * step:i * step + 12]
    facts = "\n".join(chunk)
    answer = ask("Below are lines from a solver log. In two short sentences, say how many deals had "
                 "been completed at the last line and the slowest and fastest speed seen. "
                 "Use only numbers that appear in the log.\n\n" + facts)
    last = re.search(r"([\d,]+) deals,", chunk[-1]).group(1)
    short = len(answer) <= 300 and not answer.lower().startswith(("okay", "we are", "let me", "first"))
    good = short and grounded(answer, facts) and (last in answer or last.replace(",", "") in answer)
    ok += good
    print(i, "usable" if good else "NOT usable", "|", answer[:110].replace("\n", " "))
print(f"{ok}/20 usable")
