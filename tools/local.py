"""The one doorway to the local model. It never computes anything; it only writes words.

    .venv/bin/python tools/local.py TASKFILE [-o OUTFILE]

TASKFILE is plain text: the instructions followed by the facts to write from. The answer is
saved to OUTFILE (default: TASKFILE.out) and printed. Address and model name come from config.toml.

`grounded(answer, facts)` is the check used before any model text is shown to the owner: every
number in the answer must appear in the facts, otherwise the caller falls back to a plain template.
"""
import argparse
import json
import re
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def settings():
    with open(ROOT / "config.toml", "rb") as f:
        return tomllib.load(f)["local_model"]


def ask(prompt, timeout=600):
    cfg = settings()
    body = json.dumps({
        "model": cfg["model"], "stream": False, "think": False,
        "messages": [{"role": "user", "content": "/no_think\n" + prompt + "\n\nThink very briefly. Put the final answer on its own line starting with ANSWER:"}],
        "options": {"temperature": 0.2, "num_predict": 900},
    }).encode()
    req = urllib.request.Request(cfg["url"] + "/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = json.load(r)["message"]["content"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    return text.rsplit("ANSWER:", 1)[1].strip() if "ANSWER:" in text else text.strip()


NUMBER = re.compile(r"\d[\d,]*\.?\d*")


def grounded(answer, facts):
    """True if every number in the answer also appears in the facts."""
    known = {n.rstrip(".,") for n in NUMBER.findall(facts)}
    known |= {n.replace(",", "") for n in known}
    return all(n.rstrip(".,") in known or n.replace(",", "").rstrip(".") in known
               for n in NUMBER.findall(answer))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("-o", "--out")
    args = ap.parse_args()
    answer = ask(Path(args.task).read_text())
    Path(args.out or args.task + ".out").write_text(answer + "\n")
    print(answer)


if __name__ == "__main__":
    sys.exit(main())
