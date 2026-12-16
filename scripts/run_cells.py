#!/usr/bin/env python3
"""Run explicit (arm, split) cells — for parallel disjoint runners."""
import sys, importlib.util
spec = importlib.util.spec_from_file_location(
    "rs", __file__.replace("run_cells.py", "run_sweeps.py"))
rs = importlib.util.module_from_spec(spec); spec.loader.exec_module(rs)

OP = "diff:chain_rule_diff,eq:factor_eq,identity:coeff_compare_identity,int:direct_int"

if __name__ == "__main__":
    # args: arm n[:split] pairs, e.g. repair_ladder 2000:val ...
    fails = 0
    for spec_str in sys.argv[1:]:
        arm, _, rest = spec_str.partition(":")
        n_s, _, split = rest.partition(":")
        n = int(n_s)
        meta = dict((a[0], a) for a in rs.ARMS)[arm]
        idx, extra, mem = meta[1], meta[2], meta[3]
        fails += rs.run_cell(arm, split, 1000 + idx, extra, mem, n, 0,
                             train_selected_op=OP)
    sys.exit(1 if fails else 0)
