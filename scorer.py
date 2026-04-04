"""
scorer.py — Vergelijk een batch-sessie uit ontleder_log.jsonl met testset.json.

Gebruik:
    python scorer.py --session "Batch-01, baseline"
    python scorer.py --session "Batch-01, baseline" --save baseline_results.json
    python scorer.py --compare "Batch-01, baseline" "Batch-03, model pro"
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

LOG_FILE    = Path("ontleder_log.jsonl")
TESTSET_FILE = Path("testset.json")

# ─────────────────────────────────────────────────────────────
# Scoring
# ─────────────────────────────────────────────────────────────
def score_entry(result: dict, expected: dict) -> dict:
    """
    Geeft een dict met deelscores terug:
      domain      — 0 of 1
      primitives  — 0, 0.5 (juist maar verkeerde volgorde) of 1
      step_count  — 0 of 1
      gap_aware   — 0, 1 of None (n.v.t. als geen gap verwacht)
      total       — gemiddelde van toepasbare scores
    """
    exp_domains = set(expected.get("domains", []))
    got_domains = set(result.get("domains", []))

    exp_steps   = expected.get("steps", [])
    got_steps   = result.get("steps", [])
    exp_prims   = [s["primitive"] for s in exp_steps]
    got_prims   = [s["primitive"] for s in got_steps]
    exp_gaps    = expected.get("gaps", [])

    # Domein
    domain_score = 1 if exp_domains == got_domains else 0

    # Primitieven
    if exp_prims == got_prims:
        prim_score = 1.0
    elif set(exp_prims) == set(got_prims):
        prim_score = 0.5
    else:
        prim_score = 0.0

    # Stap-count
    step_score = 1 if len(exp_prims) == len(got_prims) else 0

    # Gap-awareness: verwacht lege stappen + model geeft ook lege stappen
    if exp_gaps:
        if len(exp_prims) == 0:
            # Volledige gap: model moet ook lege stappen geven
            gap_score = 1 if len(got_prims) == 0 else 0
        else:
            # Gedeeltelijke gap (ontbrekend veld/primitief): primitief-score telt
            gap_score = None
    else:
        gap_score = None

    # Totaal: gemiddelde van toepasbare scores
    applicable = [domain_score, prim_score, step_score]
    if gap_score is not None:
        applicable.append(gap_score)
    total = sum(applicable) / len(applicable)

    return {
        "domain":     domain_score,
        "primitives": prim_score,
        "step_count": step_score,
        "gap_aware":  gap_score,
        "total":      round(total, 3),
    }

# ─────────────────────────────────────────────────────────────
# Data laden
# ─────────────────────────────────────────────────────────────
def load_log(session: str) -> dict:
    entries = {}
    with LOG_FILE.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            if e.get("session") == session and e.get("question_id"):
                entries[e["question_id"]] = e
    return entries

def load_testset() -> dict:
    with TESTSET_FILE.open(encoding="utf-8") as f:
        items = json.load(f)
    return {item["id"]: item for item in items}

# ─────────────────────────────────────────────────────────────
# Rapport
# ─────────────────────────────────────────────────────────────
def build_report(session: str, entries: dict, testset: dict, use_verified: bool = False) -> dict:
    results = {}
    for qid, item in testset.items():
        expected = item.get("expected")
        if not expected:
            continue
        entry = entries.get(qid)
        if not entry:
            results[qid] = {
                "category": item["category"], "question": item["question"],
                "scores": None, "status": "missing",
            }
            continue
        # Gebruik verified_result als beschikbaar en gevraagd
        if use_verified and "verified_result" in entry:
            result_data = entry["verified_result"]
            was_corrected = entry.get("was_corrected", False)
        else:
            result_data = entry["result"]
            was_corrected = False
        scores = score_entry(result_data, expected)
        results[qid] = {
            "category":       item["category"],
            "question":       item["question"],
            "scores":         scores,
            "status":         "ok",
            "was_corrected":  was_corrected,
            "got_primitives": [s["primitive"] for s in result_data.get("steps", [])],
            "exp_primitives": [s["primitive"] for s in expected.get("steps", [])],
        }

    # Totalen per categorie
    cat_totals = defaultdict(list)
    all_totals = []
    for qid, r in results.items():
        if r["status"] == "ok" and r["scores"]:
            cat_totals[r["category"]].append(r["scores"]["total"])
            all_totals.append(r["scores"]["total"])

    category_summary = {
        cat: {"n": len(scores), "avg": round(sum(scores)/len(scores), 3)}
        for cat, scores in cat_totals.items()
    }
    overall = round(sum(all_totals)/len(all_totals), 3) if all_totals else 0

    # Haal model op uit eerste entry
    model = next((e.get("model","?") for e in entries.values()), "?")

    return {
        "session": session,
        "model": model,
        "overall": overall,
        "category_summary": category_summary,
        "questions": results,
    }

def print_report(report: dict, show_detail: bool = True) -> None:
    W = 72
    print("=" * W)
    print(f"Sessie  : {report['session']}")
    print(f"Model   : {report['model']}")
    print(f"Overall : {report['overall']:.0%}")
    print()
    print("Per categorie:")
    for cat, s in sorted(report["category_summary"].items()):
        bar_n = round(s["avg"] * 20)
        bar = "█" * bar_n + "░" * (20 - bar_n)
        print(f"  {cat:<8} {bar} {s['avg']:.0%}  ({s['n']} vragen)")
    print()

    if not show_detail:
        return

    def sym(v):
        if v is None: return "·"
        if v >= 1:    return "✓"
        if v >= 0.5:  return "½"
        return "✗"

    print(f"{'ID':<5} {'Cat':<10} {'Dom':>3} {'Prim':>4} {'Cnt':>3} {'Gap':>3} {'Tot':>5}  Verschil")
    print("-" * W)
    for qid, r in sorted(report["questions"].items()):
        if r["status"] == "missing":
            print(f"{qid:<5} {r['category']:<10}  —  ontbreekt in log")
            continue
        s = r["scores"]
        corrected_marker = "✎" if r.get("was_corrected") else " "
        diff = ""
        if r["got_primitives"] != r["exp_primitives"]:
            diff = f"got={r['got_primitives']}  exp={r['exp_primitives']}"
        print(
            f"{qid:<5} {r['category']:<10}"
            f" {sym(s['domain']):>3} {sym(s['primitives']):>4} {sym(s['step_count']):>3}"
            f" {sym(s['gap_aware']):>3} {s['total']:>5.0%} {corrected_marker} {diff}"
        )
    print("=" * W)

def print_compare(rep_a: dict, rep_b: dict) -> None:
    W = 80
    label_a = rep_a["session"][:20]
    label_b = rep_b["session"][:20]
    print("=" * W)
    print(f"Vergelijking: [{label_a}]  vs  [{label_b}]")
    print(f"Model A: {rep_a['model']}")
    print(f"Model B: {rep_b['model']}")
    print()
    print(f"{'':14} {'Overall':>8}  {'Mail':>6} {'Agenda':>7} {'Weer':>6} {'Plex':>6} {'Multi':>6}")
    for label, rep in [(label_a, rep_a), (label_b, rep_b)]:
        cats = rep["category_summary"]
        print(
            f"  {label:<12} {rep['overall']:>8.0%}"
            f"  {cats.get('Mail',{}).get('avg',0):>6.0%}"
            f"  {cats.get('Agenda',{}).get('avg',0):>7.0%}"
            f"  {cats.get('Weer',{}).get('avg',0):>6.0%}"
            f"  {cats.get('Plex',{}).get('avg',0):>6.0%}"
            f"  {cats.get('Multi',{}).get('avg',0):>6.0%}"
        )
    print()

    # Vraag-voor-vraag delta
    print(f"{'ID':<5} {'Cat':<7}  {'A Tot':>6}  {'B Tot':>6}  {'Delta':>7}  Winnaar")
    print("-" * W)
    all_ids = sorted(set(rep_a["questions"]) | set(rep_b["questions"]))
    for qid in all_ids:
        ra = rep_a["questions"].get(qid)
        rb = rep_b["questions"].get(qid)
        ta = ra["scores"]["total"] if ra and ra["status"]=="ok" else None
        tb = rb["scores"]["total"] if rb and rb["status"]=="ok" else None
        if ta is None and tb is None:
            continue
        cat = (ra or rb).get("category","?")
        ta_str = f"{ta:.0%}" if ta is not None else "  — "
        tb_str = f"{tb:.0%}" if tb is not None else "  — "
        if ta is not None and tb is not None:
            delta = tb - ta
            delta_str = f"{delta:+.0%}"
            winner = "B" if delta > 0.05 else ("A" if delta < -0.05 else "=")
        else:
            delta_str = "  —  "
            winner = "?"
        print(f"{qid:<5} {cat:<7}  {ta_str:>6}  {tb_str:>6}  {delta_str:>7}  {winner}")
    print("=" * W)

# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Scorer voor Sage Ontleder batches")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--session", "-s", help="Sessienaam om te scoren")
    group.add_argument("--compare", "-c", nargs=2, metavar=("SESSIE_A", "SESSIE_B"),
                       help="Vergelijk twee sessies")
    group.add_argument("--compare-verify", metavar="SESSIE",
                       help="Vergelijk eerste pass vs. verified pass van dezelfde sessie")
    parser.add_argument("--verified", action="store_true",
                        help="Scoor op verified_result in plaats van result")
    parser.add_argument("--save", help="Sla rapport op als JSON (bijv. baseline_results.json)")
    parser.add_argument("--no-detail", action="store_true",
                        help="Toon alleen samenvatting, geen per-vraag detail")
    args = parser.parse_args()

    testset = load_testset()

    if args.compare:
        entries_a = load_log(args.compare[0])
        entries_b = load_log(args.compare[1])
        rep_a = build_report(args.compare[0], entries_a, testset)
        rep_b = build_report(args.compare[1], entries_b, testset)
        print_compare(rep_a, rep_b)
        if args.save:
            with open(args.save, "w", encoding="utf-8") as f:
                json.dump({"a": rep_a, "b": rep_b}, f, indent=2, ensure_ascii=False)
            print(f"\nOpgeslagen: {args.save}")

    elif args.compare_verify:
        entries = load_log(args.compare_verify)
        rep_first    = build_report(args.compare_verify, entries, testset, use_verified=False)
        rep_verified = build_report(args.compare_verify, entries, testset, use_verified=True)
        rep_first["session"]    += " [eerste pass]"
        rep_verified["session"] += " [na verify]"
        print_compare(rep_first, rep_verified)
        if args.save:
            with open(args.save, "w", encoding="utf-8") as f:
                json.dump({"first": rep_first, "verified": rep_verified}, f,
                          indent=2, ensure_ascii=False)
            print(f"\nOpgeslagen: {args.save}")

    else:
        entries = load_log(args.session)
        report  = build_report(args.session, entries, testset, use_verified=args.verified)
        if args.verified:
            report["session"] += " [verified]"
        print_report(report, show_detail=not args.no_detail)
        if args.save:
            with open(args.save, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            print(f"\nOpgeslagen: {args.save}")

if __name__ == "__main__":
    main()
