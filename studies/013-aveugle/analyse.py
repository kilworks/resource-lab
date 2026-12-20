"""Opens the key. python analyse.py"""
import json, math, os, pathlib

W = pathlib.Path(os.environ.get("BLIND_WORK", "D:/resource-lab-tmp/013"))


def verdict(key, answers):
    chosen = [(k["clip"], k[str(a["choice"])], {k["1"], k["2"]}) for k, a in zip(key, answers)]
    real = [c for c in chosen if "nouveau" in c[2]]
    wins = sum(c[1] == "nouveau" for c in real)
    return wins, len(real), all(c[1] == "ancien" for c in chosen if "abime" in c[2]), real


if __name__ == "__main__":
    k = [{"clip": "x", "1": "ancien", "2": "nouveau"}] * 16 + [{"clip": "y", "1": "abime", "2": "ancien"}]
    assert verdict(k, [{"choice": 2}] * 17)[:3] == (16, 16, True) and verdict(k, [{"choice": 1}] * 17)[:3] == (0, 16, False)
    key = json.loads((W / "key.json").read_text(encoding="utf-8"))
    answers = [json.loads(l) for l in open(W / "answers.jsonl")]
    if len(answers) < len(key) or [a["trial"] for a in answers] != list(range(len(key))):
        raise SystemExit(f"{len(answers)} réponses sur {len(key)} : la clé reste fermée")
    wins, n, valid, real = verdict(key, answers)
    p = sum(math.comb(n, i) for i in range(wins, n + 1)) / 2**n
    print(f"témoins : {'bien jugés' if valid else 'ratés, la séance ne compte pas'}\nnouveau réglage choisi {wins} fois sur {n} (hasard : {100 * p:.1f} %)")
    print("H1", "confirmée" if valid and wins >= 12 else "rejetée")
    for clip in sorted({c[0] for c in real}):
        print(clip, sum(c[1] == "nouveau" for c in real if c[0] == clip), "sur 2")
