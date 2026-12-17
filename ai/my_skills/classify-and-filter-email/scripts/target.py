"""Preview one Gmail query and apply only the reviewed changes."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "gmail"))
import manage as m
from api import ApiError, Gmail, authorize, refresh


def connect(account, client=None):
    if client:
        if client.resolve().is_relative_to(m.RULES.parents[1]):
            raise ValueError("Keep the OAuth client outside the repository.")
        gmail = Gmail(authorize(client, account))
    else:
        if sys.platform != "win32":
            raise ValueError("Supply --client on this platform.")
        import windows_credentials
        credentials = windows_credentials.load(account)
        gmail = Gmail(refresh(credentials), renew=lambda: refresh(credentials))
    if gmail.call("GET", "profile")["emailAddress"].casefold() != account.casefold():
        raise ValueError("Unexpected Gmail account.")
    return gmail


def states(gmail, ids):
    def read(key):
        item = gmail.call("GET", f"messages/{key}", params={
            "format": "minimal", "fields": "id,labelIds",
        })
        return key, sorted(item.get("labelIds", []))

    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(pool.map(read, sorted(ids)))


def preview(gmail, config, current, args):
    # Match the original clause. All compiled clauses share deletion exclusions.
    found = [(rule, i) for rule in config["rules"] if rule["name"] == args.rule
             for i, text in enumerate(rule.get("queries", [rule.get("sender", "")]))
             if args.contains.casefold() in text.casefold()]
    if len(found) != 1:
        raise ValueError(f"Expected one rule clause, found {len(found)}. Refine --contains.")
    rule, index = found[0]
    if rule.get("read") or rule.get("archive"):
        raise ValueError("Use the reviewed workflow for read or archive actions.")
    compiled = next(r for r in m.compile_rules(config) if r["name"] == args.rule)
    query = compiled["queries"][index]
    labels = m.label_plan(config, current)
    names = rule["labels"]
    ids = labels["ids"]
    if any(ids[name] in labels["rename"] or name in labels["merge"].values()
           for name in names):
        raise ValueError("Resolve the pending label rename first.")
    specs = [s for name, s in m.future_filters(config, ids)
             if name == args.rule and s["criteria"]["query"] == query]
    if len(specs) != len(names) or len(set(names)) != len(names):
        raise ValueError("Ambiguous filter definitions.")
    matches = sorted(m.matches(gmail, [query + " " + m.ACTIVE]))
    selected = matches if args.mode != "filters" else []
    if args.message:
        if not set(args.message).issubset(selected):
            raise ValueError("Each selected message must be an active match.")
        selected = set(args.message)
    if args.mode == "labels" and not selected:
        raise ValueError("No active matches to label.")
    before = states(gmail, selected)
    if any({"TRASH", "DRAFT", "SPAM"} & set(v) for v in before.values()):
        raise ValueError("Mailbox changed during the search. Preview again.")
    return {
        "account": args.account, "inventory": m.digest(current), "rules": m.digest(config),
        "query": query, "matches": matches, "before": before,
        "filters": specs if args.mode != "labels" else [],
        "labels": {n: ids[n] for n in names},
        "create": [n for n in names if n in labels["create"]],
        "updates": rule.get("updates", False),
    }


def changes(plan):
    add = set(plan["labels"].values())
    remove = set()
    if plan["updates"]:
        add.add(m.UPDATES)
        remove.update(m.OTHER_CATEGORIES)
    expected = {}
    batches = defaultdict(list)
    for key, old in plan["before"].items():
        before = set(old)
        after = (before - remove) | add
        expected[key] = after
        if after != before:
            batches[tuple(sorted(after - before)), tuple(sorted(before - after))].append(key)
    return expected, batches


def apply(gmail, plan, current):
    labels = plan["labels"]
    for name in plan["create"]:
        labels[name] = gmail.call("POST", "labels", data={"name": name}, retry=False)["id"]
    installed = {m.filter_key(f) for f in current["filters"]}
    wanted = set()
    for spec in plan["filters"]:
        action = spec["action"]
        action["addLabelIds"] = [labels.get(x, x) for x in action["addLabelIds"]]
        key = m.filter_key(spec)
        if key not in installed:
            m.ensure_filter(gmail, spec)
            installed.add(key)
        wanted.add(key)
    final = m.inventory(gmail)
    if not labels.items() <= {(x["name"], x["id"]) for x in final["labels"]}:
        raise ValueError("Label verification failed.")
    if not wanted <= {m.filter_key(f) for f in final["filters"]}:
        raise ValueError("Filter verification failed.")
    expected, batches = changes(plan)
    for (add, remove), message_ids in batches.items():
        m.batch_modify(gmail, message_ids, add, remove)
    actual = states(gmail, expected)
    failed = [k for k in expected if set(actual[k]) != expected[k]]
    if failed:
        raise ValueError(f"Recheck {len(failed)} messages with unexpected label changes.")
    return {"verified_filters": len(wanted), "verified_messages": len(actual),
            "modified_messages": sum(map(len, batches.values())), "created_labels": plan["create"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--client", type=Path, help="Desktop OAuth JSON instead of saved Windows access")
    parser.add_argument("--rule", required=True, help="Exact rule name in gmail/rules.json")
    parser.add_argument("--contains", required=True, help="Unique fragment of one raw query or sender")
    parser.add_argument("--mode", choices=["labels", "filters", "both"], required=True)
    parser.add_argument("--message", action="append", help="Restrict historical changes to this ID (repeatable)")
    parser.add_argument("--apply", metavar="DIGEST", help="Apply a matching preview")
    args = parser.parse_args()
    gmail = connect(args.account, args.client)
    current = m.inventory(gmail)
    plan = preview(gmail, m.load_json(m.RULES), current, args)
    digest = m.digest(plan)
    counts = Counter(m.filter_key(f) for f in current["filters"])
    copies = [counts[m.filter_key(f)] for f in plan["filters"]]
    if args.apply:
        if args.apply != digest:
            raise ValueError("Preview changed. Review a fresh preview before applying.")
        print(apply(gmail, plan, current))
        return
    folder = m.state_root() / f"target-{uuid4().hex}"
    folder.mkdir(mode=0o700, parents=True)
    m.save_json(folder / "backup.json", current)
    m.save_json(folder / "plan.json", plan)
    expected, batches = changes(plan)
    pending = sum(map(len, batches.values()))
    print({"matches": len(plan["matches"]), "selected": len(expected),
           "already_correct": len(expected) - pending, "to_modify": pending,
           "labels_to_create": plan["create"],
           "filters_to_create": copies.count(0), "reuse": len(copies) - copies.count(0),
           "duplicate_filters": sum(max(0, n - 1) for n in copies)})
    print(f"Review {folder / 'plan.json'}")
    print(f"Digest {digest}")


if __name__ == "__main__":
    try:
        main()
    except (ApiError, KeyError, OSError, ValueError) as exc:
        sys.exit(str(exc))
