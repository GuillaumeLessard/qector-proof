import json
import difflib
import sys

VOLATILE = {
    "generated_at_utc", "environment", "elapsed", "elapsed_seconds",
    "elapsed_s", "elapsed_ms", "duration", "timestamp", "run_id",
    "host", "hostname", "raw_gf2_rank_ms", "verified_wrapper_ms",
    "overhead_ratio",
}


def strip(d):
    if isinstance(d, dict):
        return {k: strip(v) for k, v in d.items() if k not in VOLATILE}
    if isinstance(d, list):
        return [strip(x) for x in d]
    return d


def main():
    a = json.load(open("proof_artifacts_run_a/certified_master_proof.json"))
    b = json.load(open("proof_artifacts_run_b/certified_master_proof.json"))
    sa, sb = strip(a), strip(b)
    equal = sa == sb
    print("EQUAL after stripping volatile fields:", equal)
    if not equal:
        ta = json.dumps(sa, indent=2, sort_keys=True).splitlines()
        tb = json.dumps(sb, indent=2, sort_keys=True).splitlines()
        diff = list(difflib.unified_diff(ta, tb, lineterm=""))
        print("\n".join(diff[:200]))
        print("...total diff lines:", len(diff))
        sys.exit(1)


if __name__ == "__main__":
    main()
