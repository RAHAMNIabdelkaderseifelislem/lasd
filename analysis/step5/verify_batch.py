"""Verify batch edits in the compiled PDF text (read-only).

Each check: (id, label, phrase, expect) where expect = 'present' (>=1 hit) or
'absent' (0 hits). Matching is on whitespace-normalised lines; if a phrase wraps,
a flattened page match is used and reported as 'flat'.
"""
import re, sys
txt = open("analysis/step5/pdf_after.txt").read()
parts = re.split(r"\n=====PAGE (\d+)=====\n", txt)
pages = {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}

def norm(s):
    return re.sub(r"\s+", " ", s).strip()

def find(phrase):
    hits = []
    for pg, body in pages.items():
        for ln, line in enumerate(body.split("\n"), 1):
            if phrase in norm(line):
                hits.append((pg, ln, "line"))
        flat = norm(body)
        if not any(h[0] == pg for h in hits) and phrase in flat:
            hits.append((pg, 0, "flat"))
    return hits

CHECKS = [
 ("C1", "AI statement present, marked [TO CONFIRM]", "Use of generative AI. [TO CONFIRM]", "present"),
 ("C2", "Author contributions marked [TO CONFIRM]", "Author contributions. [TO CONFIRM]", "present"),
 ("C3", "old AI sentence 'language correction only' removed", "language correction only", "absent"),
 ("C4", "availability: 'released upon acceptance' (Declarations)", "will be released upon acceptance", "present"),
 ("C5", "availability: 'publicly available' removed from Declarations", "publicly available in the GitHub", "absent"),
 ("C6", "verifier: 'shares no code with SymPy' removed", "shares no code with SymPy", "absent"),
 ("C7", "abstract: 'only verified outcomes count' removed", "only verified outcomes count", "absent"),
 ("C8", "abstract: one-seed scope qualifier", "at one audit seed per instance", "present"),
 ("C9", "budget-matched wording removed", "budget-matched", "absent"),
 ("C10", "bandit_only no longer 'linucb + memory'", "linucb + memory", "absent"),
 ("C11", "bandit_only replicate row", "UCB1 (memory ignored)", "present"),
 ("C12", "llm_bandit old row 'retrieval + op-stats' removed", "retrieval + op-stats", "absent"),
 ("C13", "llm_bandit row: LinUCB suggestion", "LLM + retrieved episodes + LinUCB suggestion", "present"),
 ("C14", "A8 described as one allowed call / guard", "one allowed LLM call", "present"),
 ("C15", "A8 'one LLM call' removed", "and one LLM call", "absent"),
 ("C16", "A1 no longer 'disables the independent verifier'", "disables the independent verifier", "absent"),
 ("C17", "A1 L2/L3 description", "disables the leaf (L2) and reconstruction (L3) checks", "present"),
 ("C18", "token budget removed from text", "4,000 tokens", "absent"),
 ("C19", "token figure 286 removed", "286 tokens", "absent"),
 ("C20", "token column removed from Table 7", "mean tokens", "absent"),
 ("C21", "'no token budget is enforced' stated", "No token budget is enforced", "present"),
 ("C22", "shared-dependency claim removed", "removing the shared-dependency risk", "absent"),
 ("C23", "shared parser disclosed", "shares only the expression parser", "present"),
 ("C24", "agreeing-error claim removed", "cannot produce agreeing wrong answers", "absent"),
 ("C25", "'re-derived in exact rational arithmetic' removed", "re-derived in exact rational arithmetic", "absent"),
 ("C26", "L3 described as reconstruction check", "reconstruction check", "present"),
 ("C27", "L4 described as root check (not evaluation-only)", "L4 root check", "present"),
 ("C28", "L4 'evaluation mode only' removed", "evaluation mode only", "absent"),
 ("C29", "Sturm not claimed for eq check", "Sturm sequences are not used", "present"),
 ("C30", "LADDER 90% qualified with TTRL", "90% with TTRL", "present"),
 ("C31", "LADDER bare '~90%' removed", "~90%", "absent"),
 ("C32", "Table 5b reference now Table 5 (matched IID/OOD)", "matched gaps are -50.4 pp and -39.2 pp (Table 5)", "present"),
 ("C33", "18 flagged: six both / six L2 / six L4", "six by both L2 and L4", "present"),
 ("C34", "old '7 L4 + 11 L2' claim removed", "Seven are rejected by the root check", "absent"),
 ("C35", "old '57 rejected records in 11 arms' removed", "in 11 arms", "absent"),
 ("C36", "§5.3 seed dependence present", "Seed dependence and the flagged instances", "present"),
 ("C37", "18-instance table caption", "The 18 correct direct-solver answers", "present"),
 ("C38", "tab:52 referenced in text as Table 4", "Table 4 lists the layer verdicts", "present"),
 ("C39", "memory: 'verified experiences' removed from §4.5", "retrieved verified experiences", "absent"),
 ("C40", "strategist 'VERIFIED STATISTICS' not populated", "never populated", "present"),
 ("C41", "S&D K=3 staging stated as not implemented", "K = 3 staged fallback of S&D is not implemented", "present"),
 ("C42", "1,871 open residual kept", "1,871 are an open residual", "present"),
 ("C43", "Newell & Simon 1972 in references", "Human Problem Solving", "present"),
 ("C44", "Meta-LADDER bracketed editorial note removed", "[Conference-presentation abstract", "absent"),
 ("C45", "AlphaIntegrator arXiv-ID prefix removed", "[2410.02666] AlphaIntegrator", "absent"),
 ("C46", "LADDER TTRL note in references", "test-time RL (TTRL)", "present"),
 ("C47", "lambda 0.01 time penalty rendered", "time penalty", "present"),
 ("C48", "no 'bandit-evidence' wording", "bandit-evidence", "absent"),
 ("C49", "no 'op-stat' wording anywhere", "op-stat", "absent"),
 ("C50", "no 'verified experiences' wording", "verified experiences", "absent"),
 ("C51", "no 'bandit-with-memory'", "bandit-with-memory", "absent"),
 ("C52", "no 'publicly available' anywhere", "publicly available", "absent"),
 ("C53", "no 'shared-dependency' anywhere", "shared-dependency", "absent"),
 ("C54", "no 'budget-matched' anywhere", "budget-matched", "absent"),
 ("C55", "A1 'no-verifier' ablation wording", "no-verifier", "absent"),
]
bad = 0
for cid, label, phrase, expect in CHECKS:
    h = find(phrase)
    ok = (len(h) >= 1) if expect == "present" else (len(h) == 0)
    bad += (not ok)
    where = ", ".join(f"p{p}:{l}{'' if k=='line' else '(' + k + ')'}" for p, l, k in h[:4]) or "-"
    print(f"{cid} {'PASS' if ok else 'FAIL'} [{expect}] {label} | hits={len(h)} @ {where}")
print("FAILS:", bad)
