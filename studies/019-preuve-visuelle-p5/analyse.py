"""Opens Study 019 blind test key. python analyse.py"""
import json, math, os, pathlib

W = pathlib.Path(os.environ.get("BLIND19_WORK", "D:/resource-lab-tmp/019"))


def verdict(key, answers):
    chosen = [(k["clip"], k[str(a["choice"])], {k["1"], k["2"]}) for k, a in zip(key, answers)]
    valid = all(c[1] == "D_stock" for c in chosen if "abime" in c[2])
    vs_prod = [c for c in chosen if c[2] == {"NOVA-60", "prod_old"}]
    vs_d = [c for c in chosen if c[2] == {"NOVA-60", "D_stock"}]
    return valid, sum(c[1] == "NOVA-60" for c in vs_prod), len(vs_prod), sum(c[1] == "NOVA-60" for c in vs_d), len(vs_d)


if __name__ == "__main__":
    # Self-test
    k = [{"clip": "x", "1": "prod_old", "2": "NOVA-60"}] * 8 + [{"clip": "x", "1": "D_stock", "2": "NOVA-60"}] * 8 + [{"clip": "y", "1": "abime", "2": "D_stock"}] * 2
    assert verdict(k, [{"choice": 2}] * 18) == (True, 8, 8, 8, 8)
    assert verdict(k, [{"choice": 1}] * 18) == (False, 0, 8, 0, 8)

    key = json.loads((W / "key.json").read_text(encoding="utf-8"))
    ans_p = W / "answers.jsonl"
    if not ans_p.exists():
        raise SystemExit("0 réponses enregistrées : lance python serve.py puis ouvre http://127.0.0.1:8843")
    answers = [json.loads(l) for l in ans_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    if len(answers) < len(key) or [a["trial"] for a in answers] != list(range(len(key))):
        raise SystemExit(f"{len(answers)} réponses sur {len(key)} : la clé reste fermée")
    valid, wp, np_, wd, nd = verdict(key, answers)
    pp = sum(math.comb(np_, i) for i in range(wp, np_ + 1)) / 2**np_
    pd = sum(math.comb(nd, i) for i in range(wd, nd + 1)) / 2**nd
    print(f"Témoins : {'bien jugés (2/2)' if valid else 'ratés, la séance ne compte pas'}")
    print(f"NOVA-60 contre prod_old : {wp}/{np_} (hasard : {100*pp:.1f} %) -> H1 {'CONFIRMEE' if valid and wp >= 7 else 'REJETEE'}")
    print(f"NOVA-60 contre D_stock  : {wd}/{nd} (hasard : {100*pd:.1f} %) -> H2 {'CONFIRMEE' if valid and wd >= 7 else 'REJETEE'}")
