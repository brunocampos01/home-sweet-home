"""Plan and apply personal Gmail filters through the official REST API."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import getaddresses
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

from api import ApiError, Gmail, authorize, receive_access_token, refresh


RULES = Path(__file__).with_name("rules.json")
UPDATES = "CATEGORY_UPDATES"
OTHER_CATEGORIES = {"CATEGORY_PERSONAL", "CATEGORY_PROMOTIONS",
                    "CATEGORY_SOCIAL", "CATEGORY_FORUMS"}
ACTIVE = "-in:trash -in:spam -in:drafts"
GITHUB_LIST = "list:nsx-data-dbx-platform.NSXBet.github.com"
OLD_INTERVIEW = {"Interview", "@spokeo.com", "@able.co"}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def alternatives(terms):
    return "{" + " ".join(terms) + "}"


def from_query(senders):
    return alternatives(f"from:{sender}" for sender in senders)


def papyrus_label(name):
    name = name.casefold()
    return name == "papyrus" or name.startswith("papyrus/")


def compile_rules(config):
    deletion = [f"from:{domain}" for rule in config["trash"] for domain in rule["domains"]]
    deletion += [GITHUB_LIST, f"({from_query(config['papyrus_senders'])} -{config['ufsc']})"]
    exclude_deletion = "-" + alternatives(deletion)
    rules = []
    for rule in config["rules"]:
        if "sender" in rule:
            queries = [f"from:{rule['sender']}"]
        else:
            queries = rule["queries"]
        exclusion = f" -{rule['exclude']}" if rule.get("exclude") else ""
        rules.append({**rule, "queries": [
            f"{query} {exclude_deletion}{exclusion}" for query in queries
        ]})
    return rules


def queries_for_backfill(config):
    # Existing Papyrus messages are selected by their exact label IDs.
    # A future filter is never inferred from a historical query involving labels.
    queries = {rule["name"]: [f"{query} {ACTIVE}" for query in rule["queries"]]
               for rule in compile_rules(config)}
    queries.update({
        rule["name"]: [f"in:anywhere {from_query(rule['domains'])} -in:drafts"]
        for rule in config["trash"]
    })
    for rule in config["rules"]:
        if rule.get("include_trashed"):
            first = queries[rule["name"]][0]
            queries[rule["name"]][0] = "in:anywhere " + first.replace("-in:trash ", "")
    return queries


def filter_key(item):
    criteria = {key: value for key, value in item.get("criteria", {}).items() if value}
    if not criteria.get("size"):
        criteria.pop("sizeComparison", None)
    action = {key: sorted(value) if isinstance(value, list) else value
              for key, value in item.get("action", {}).items() if value}
    return digest({"criteria": criteria, "action": action})


def spec(query, *, labels=(), remove=(), sender=None):
    criteria = {"query": query}
    if sender:
        criteria["from"] = sender
    action = {}
    if labels:
        action["addLabelIds"] = list(labels)
    if remove:
        action["removeLabelIds"] = list(remove)
    return {"criteria": criteria, "action": action}


def future_filters(config, labels):
    for rule in compile_rules(config):
        for query in rule["queries"]:
            for index, name in enumerate(rule["labels"]):
                add = [labels[name]]
                if index == 0 and rule.get("updates"):
                    add.append(UPDATES)
                remove = []
                if rule.get("read"):
                    remove.append("UNREAD")
                if rule.get("archive"):
                    remove.append("INBOX")
                yield rule["name"], spec(query, labels=add, remove=remove,
                                         sender=rule.get("sender"))
    for rule in config["trash"]:
        remove = ["UNREAD"] if rule["read"] else []
        yield rule["name"], spec(from_query(rule["domains"]),
                                 labels=["TRASH"], remove=remove)
    papyrus = from_query(config["papyrus_senders"])
    yield "Papyrus", spec(f"{papyrus} -{config['ufsc']}", labels=["TRASH"])


def inventory(gmail):
    labels = sorted(gmail.items("labels", "labels"), key=lambda label: label["id"])
    filters = sorted(gmail.items("settings/filters", "filter"), key=lambda item: item["id"])
    return {"labels": labels, "filters": filters}


def filter_changes(config, current, label_ids):
    """Retain unrelated behavior and replace filters whose actions need repair."""
    names = {label["id"]: label["name"].casefold() for label in current["labels"]}
    old_ids = {key.casefold(): label_ids[dest] for key, dest in config["renames"].items()
               if key.casefold() in names.values() and key.casefold() != dest}
    desired = list(future_filters(config, label_ids))
    property_rule = next(rule for rule in config["rules"] if rule["name"] == "imóveis")
    property_scope = alternatives(f"({query})" for query in property_rule["queries"])
    remove = {}
    existing = defaultdict(list)
    for item in current["filters"]:
        action = item.get("action", {})
        adds = action.get("addLabelIds", [])
        source = [names.get(label, label) for label in adds]
        criteria = item.get("criteria", {})
        replacement = {"criteria": dict(criteria), "action": dict(action)}
        changed = False
        if source == ["jobs/interview"] and sum(bool(value) for value in action.values()) == 1 and (
            criteria.get("query") in OLD_INTERVIEW or criteria.get("from") in OLD_INTERVIEW
        ) and sum(bool(value) for value in criteria.values()) == 1:
            remove[item["id"]] = "critério amplo de entrevista"
            continue
        if ("jobs" in source and set(adds) & OTHER_CATEGORIES and len(criteria) == 1
                and criteria.get("query", "").casefold() in {"interview", "entrevista"}):
            remove[item["id"]] = "regra genérica de Jobs em conflito com Atualizações"
            keep = [label for label in adds if label not in OTHER_CATEGORIES | {label_ids["jobs"]}]
            other_actions = {key: value for key, value in action.items() if key != "addLabelIds"}
            if keep:
                other_actions["addLabelIds"] = keep
            if any(other_actions.values()):
                desired.append(("ajuste de filtro existente", {
                    "criteria": criteria, "action": other_actions,
                }))
            continue
        if (set(source) & {"financial/leiloes", "financial/leilões"}
                and set(adds) & OTHER_CATEGORIES and len(criteria) == 1
                and criteria.get("query", "").casefold() in {"leilao", "leilão", "leiloes", "leilões"}):
            remove[item["id"]] = "categoria antiga em conflito com Imóveis"
            term = criteria["query"]
            keep = [label for label in adds if label not in OTHER_CATEGORIES]
            desired.extend((
                ("ajuste de filtro existente", {"criteria": {"query": f"{term} -{property_scope}"},
                                                "action": action}),
                ("ajuste de filtro existente", {"criteria": {"query": f"{term} {property_scope}"},
                                                "action": {**action, "addLabelIds": keep}}),
            ))
            continue
        for field in ("addLabelIds", "removeLabelIds"):
            original = action.get(field, [])
            updated = list(dict.fromkeys(old_ids.get(names.get(label), label)
                                         for label in original))
            if updated != original:
                replacement["action"][field] = updated
                changed = True
        if "TRASH" in adds and any(papyrus_label(name) for name in source):
            query = criteria.get("query", "")
            guard = "-" + config["ufsc"]
            if guard not in query:
                replacement["criteria"]["query"] = f"{query} {guard}".strip()
                changed = True
        if changed:
            remove[item["id"]] = "substituído para migrar marcador ou proteger UFSC"
            desired.append(("ajuste de filtro existente", replacement))
        else:
            existing[filter_key(item)].append(item["id"])

    create, reuse = {}, {}
    for name, item in desired:
        key = filter_key(item)
        if key in existing:
            reuse[existing[key][0]] = name
        else:
            create[key] = {"rule": name, "filter": item}
    for equivalent in existing.values():
        for identifier in equivalent[1:]:
            remove[identifier] = "duplicata exata"
    return {"create": list(create.values()), "reuse": reuse, "remove": remove}


def label_plan(config, current):
    existing = {label["name"].casefold(): label for label in current["labels"]}
    aliases = {target: old for old, target in config["renames"].items()}
    rename, create, merge = {}, [], {}
    label_ids = {}
    for target in config["labels"]:
        match = existing.get(target.casefold())
        old = existing.get(aliases.get(target, "").casefold())
        if match:
            label_ids[target] = match["id"]
            if match["name"] != target:
                rename[match["id"]] = target
            if old and old["id"] != match["id"]:
                merge[old["id"]] = target
        elif old:
            label_ids[target] = old["id"]
            rename[old["id"]] = target
        else:
            label_ids[target] = target  # Placeholder used only in the plan.
            create.append(target)
    return {"ids": label_ids, "create": create, "rename": rename, "merge": merge}


def matches(gmail, queries):
    results = {}
    for query in queries:
        results.update((message["id"], message) for message in gmail.messages(query))
    return results


def metadata(gmail, resource):
    return gmail.call("GET", resource, params={
        "format": "metadata", "metadataHeaders": ["From", "To", "Cc", "Subject"],
    })


def headers(message, *fields):
    return [header["value"] for header in message.get("payload", {}).get("headers", [])
            if header["name"].casefold() in fields]


def sender_in(message, domains):
    addresses = getaddresses(headers(message, "from"))
    return any(domain == sender or domain.endswith("." + sender)
               for _, address in addresses if "@" in address
               for domain in [address.rsplit("@", 1)[1].casefold()]
               for sender in domains)


def ufsc_message(message):
    # Covers forwarded headers that appear in snippets, in addition to Gmail search.
    evidence = " ".join(headers(message, "from", "to", "cc", "subject")
                        + [message.get("snippet", "")])
    return bool(re.search(r"\bufsc\b|universidade federal de santa catarina",
                          evidence, re.IGNORECASE))


def organize(gmail, config, current, labels):
    backfill = queries_for_backfill(config)
    rules = {rule["name"]: rule for rule in config["rules"] + config["trash"]}
    trash_rules = {rule["name"] for rule in config["trash"]} | {"Papyrus", "Plastics"}
    with ThreadPoolExecutor(max_workers=10) as workers:
        rule_matches = dict(zip(backfill, workers.map(
            lambda queries: matches(gmail, queries), backfill.values())))
    for name in ("Papyrus", "Plastics"):
        rule_matches[name] = {}
    for label in current["labels"]:
        name = label["name"]
        rule_name = "Papyrus" if papyrus_label(name) else name.capitalize()
        if rule_name in {"Papyrus", "Plastics"}:
            rule_matches[rule_name].update((message["id"], message) for message in
                                           gmail.messages("-in:drafts", label["id"]))
    protected_threads = set()
    if rule_matches["Papyrus"]:
        protected_threads.update(message["threadId"] for message in
                                 gmail.messages(config["ufsc"]))
    protected = {identifier for identifier, message in rule_matches["Papyrus"].items()
                 if message["threadId"] in protected_threads}

    interviews = rule_matches["Interview"]
    included_trash_threads = {message["threadId"] for message in
                              gmail.messages(backfill["Interview"][0] + " in:trash")}
    rejected = defaultdict(set)
    print("Conferindo remetentes, conversas e estado dos e-mails encontrados.", flush=True)
    with ThreadPoolExecutor(max_workers=12) as workers:
        interview_threads = sorted({message["threadId"] for message in interviews.values()})
        messages = {}
        for thread in workers.map(lambda key: metadata(gmail, f"threads/{key}"), interview_threads):
            excluded = {"DRAFT", "SPAM"}
            if thread["id"] not in included_trash_threads:
                excluded.add("TRASH")
            interviews.update((message["id"], message) for message in thread["messages"]
                              if not excluded & set(message.get("labelIds", [])))
            messages.update((message["id"], message) for message in thread["messages"])

        remaining = sorted(set().union(*(group.keys() for group in rule_matches.values())) - messages.keys())
        messages.update(zip(remaining, workers.map(lambda key: metadata(gmail, f"messages/{key}"), remaining)))

    selected = defaultdict(set)
    for name, group in rule_matches.items():
        rule = rules.get(name, {})
        for identifier in group:
            message = messages[identifier]
            domains = rule.get("domains")
            sender = rule.get("sender")
            if name == "Papyrus" and ufsc_message(message):
                protected.add(identifier)
            if identifier in protected and name == "Papyrus":
                continue
            if domains and not sender_in(message, domains):
                rejected[name].add(identifier)
                continue
            if sender and sender not in {address.casefold() for _, address in
                                        getaddresses(headers(message, "from"))}:
                rejected[name].add(identifier)
                continue
            selected[identifier].add(name)

    changes = {}
    counts = Counter()
    accepted = Counter()
    trash_by_rule = Counter()
    for identifier, matched in selected.items():
        before = set(messages[identifier].get("labelIds", []))
        delete_matches = matched & trash_rules
        if delete_matches:
            matched = delete_matches
        add, remove = set(), set()
        if delete_matches and "TRASH" not in before:
            counts["trashed"] += 1
            trash_by_rule.update(delete_matches)
        for name in matched:
            rule = rules.get(name, {})
            accepted[name] += 1
            add.update(rule.get("labels", []))
            if rule.get("updates"):
                add.add(UPDATES)
                remove.update(OTHER_CATEGORIES)
            if rule.get("read"):
                remove.add("UNREAD")
            if rule.get("archive"):
                remove.add("INBOX")
            if name == "Airbnb":
                remove.add("travel")
            if name == "GitHub":
                remove.update(label for label in config["labels"] if label == "jobs" or label.startswith("jobs/"))
        add = {label for label in add if labels.get(label, label) not in before}
        remove = {label for label in remove if labels.get(label, label) in before}
        for label in add:
            counts[label] += 1
        counts["read"] += int("UNREAD" in remove)
        counts["archived"] += int("INBOX" in remove)
        trash = bool(delete_matches and "TRASH" not in before)
        if add or remove or trash:
            changes[identifier] = {"add": sorted(add), "remove": sorted(remove),
                                   "trash": trash}

    ambiguous = {}
    for rule in config["rules"]:
        if rule.get("ambiguous"):
            candidates = matches(gmail, [f"{rule['ambiguous']} {ACTIVE}"])
            pending = set(candidates) - set(rule_matches[rule["name"]])
            ambiguous[rule["name"]] = len(pending - {
                identifier for identifier, names in selected.items() if names & trash_rules
            })
    return changes, {"candidates": {name: len(group) for name, group in rule_matches.items()},
                     "accepted": dict(accepted), "changes": dict(counts),
                     "trash_by_rule": dict(trash_by_rule),
                     "ambiguous": ambiguous, "protected_ufsc": len(protected),
                     "rejected_sender": {name: len(ids) for name, ids in rejected.items()}}


def state_root():
    if os.name == "nt":
        base = Path(os.environ["LOCALAPPDATA"])
    else:
        base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    return base / "home-sweet-home" / "gmail"


def make_plan(gmail, account, config):
    current = inventory(gmail)
    when = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = state_root() / f"{when}-{uuid4().hex[:8]}"
    folder.mkdir(mode=0o700, parents=True)
    save_json(folder / "backup.json", current)
    print(f"Backup pela API em {folder}", flush=True)
    labels = label_plan(config, current)
    filters = filter_changes(config, current, labels["ids"])
    print(f"Inventário de {len(current['filters'])} filtros e {len(current['labels'])} marcadores.",
          flush=True)
    modifications, stats = organize(gmail, config, current, labels["ids"])
    for identifier, destination in labels["merge"].items():
        stats.setdefault("migration", {})[destination] = sum(
            1 for _ in gmail.messages(label_id=identifier))
    plan = {
        "account": account, "inventory_sha256": digest(current),
        "rules_sha256": digest(config), "labels": labels, "filters": filters,
        "messages": modifications, "dry_run": stats,
    }
    path = folder / "plan.json"
    save_json(path, plan)
    print(json.dumps({
        **stats, "label_operations": {key: value for key, value in labels.items() if key != "ids"},
        "filters_to_create": dict(Counter(item["rule"] for item in filters["create"])),
        "filters_to_reuse": dict(Counter(filters["reuse"].values())),
        "filters_to_remove": dict(Counter(filters["remove"].values())),
    }, ensure_ascii=False, indent=2), flush=True)
    return path


def ensure_filter(gmail, item):
    try:
        return gmail.call("POST", "settings/filters", data=item, retry=False)["id"]
    except ApiError as error:
        transient = (error.status in {0, 429, 500, 502, 503, 504}
                     or error.reason in {"rateLimitExceeded", "userRateLimitExceeded"})
        if not transient:
            raise
        key = filter_key(item)
        for attempt in range(4):
            time.sleep(2 ** attempt)
            for existing in gmail.items("settings/filters", "filter"):
                if filter_key(existing) == key:
                    return existing["id"]
            # A 429 response confirms the create was rejected. A connection
            # failure is ambiguous, so leave any retry to the next plan.
            if error.status == 429 or error.reason in {"rateLimitExceeded", "userRateLimitExceeded"}:
                try:
                    return gmail.call("POST", "settings/filters", data=item, retry=False)["id"]
                except ApiError as retry_error:
                    error = retry_error
        raise error


def groups_of(values, size=1000):
    for start in range(0, len(values), size):
        yield values[start:start + size]


def batch_modify(gmail, ids, add, remove):
    for batch in groups_of(ids):
        gmail.call("POST", "messages/batchModify", data={
            "ids": batch, "addLabelIds": list(add), "removeLabelIds": list(remove),
        })


def verify_messages(gmail, plan, label_ids):
    def verified(entry):
        identifier, change = entry
        try:
            item = gmail.call("GET", f"messages/{identifier}", params={
                "format": "minimal", "fields": "id,labelIds",
            })
        except ApiError as error:
            if error.status == 404:
                return identifier, False
            raise
        after = set(item.get("labelIds", []))
        added = {label_ids.get(name, name) for name in change["add"]}
        removed = {label_ids.get(name, name) for name in change["remove"]}
        if change["trash"]:
            added.add("TRASH")
        return identifier, added <= after and not after & removed

    with ThreadPoolExecutor(max_workers=12) as workers:
        return [identifier for identifier, ok in workers.map(verified, plan.items()) if not ok]


def apply_plan(gmail, account, config, path):
    plan = load_json(path)
    if account.casefold() != plan["account"].casefold() or digest(config) != plan["rules_sha256"]:
        raise ValueError("O plano foi gerado para outra conta ou versão das regras.")
    current = inventory(gmail)
    if digest(current) != plan["inventory_sha256"]:
        raise ValueError("Os filtros ou marcadores mudaram desde o plano. Gere outro plano.")

    label_ids = dict(plan["labels"]["ids"])
    completed = {"labels_created": [], "labels_renamed": [], "labels_removed": [],
                 "filters_created": {}, "filters_reused": {}, "filters_removed": {},
                 "messages_modified": 0, "messages_trashed": 0}
    report_path = path.with_name(f"applied-{uuid4().hex[:8]}.json")
    try:
        for name in plan["labels"]["create"]:
            result = gmail.call("POST", "labels", data={"name": name}, retry=False)
            label_ids[name] = result["id"]
            completed["labels_created"].append(name)
        renames = sorted(plan["labels"]["rename"].items(), key=lambda item: item[1].count("/"))
        for identifier, name in renames:
            gmail.call("PATCH", f"labels/{identifier}", data={"name": name})
            completed["labels_renamed"].append(name)

        operations = filter_changes(config, current, label_ids)
        completed["filters_reused"] = operations["reuse"]
        print(f"Aplicando {len(operations['create'])} novos filtros.", flush=True)
        for index, entry in enumerate(operations["create"], 1):
            identifier = ensure_filter(gmail, entry["filter"])
            completed["filters_created"][identifier] = entry["rule"]
            if index % 10 == 0:
                print(f"{index} filtros novos confirmados pela API.", flush=True)

        installed = {filter_key(item) for item in gmail.items("settings/filters", "filter")}
        if any(filter_key(entry["filter"]) not in installed for entry in operations["create"]):
            raise ValueError("Pelo menos um filtro novo não foi encontrado na verificação inicial.")
        for identifier, reason in operations["remove"].items():
            gmail.call("DELETE", f"settings/filters/{identifier}")
            completed["filters_removed"][identifier] = reason

        for source, destination in plan["labels"]["merge"].items():
            source_ids = {item["id"] for item in gmail.messages(label_id=source)}
            if source_ids:
                batch_modify(gmail, sorted(source_ids), [label_ids[destination]], [])
                target_ids = {item["id"] for item in gmail.messages(label_id=label_ids[destination])}
                latest_source = {item["id"] for item in gmail.messages(label_id=source)}
                if not (source_ids | latest_source) <= target_ids:
                    raise ValueError(f"Migração de {destination} ainda não foi verificada.")
            else:
                if next(gmail.messages(label_id=source), None):
                    raise ValueError(f"O marcador a migrar para {destination} recebeu mensagens.")
            gmail.call("DELETE", f"labels/{source}")
            old_name = next(label["name"] for label in current["labels"] if label["id"] == source)
            completed["labels_removed"].append(old_name)
            completed.setdefault("messages_migrated", {})[destination] = len(source_ids)

        updates = defaultdict(list)
        trash_ids = []
        for identifier, change in plan["messages"].items():
            add = tuple(label_ids.get(name, name) for name in change["add"])
            remove = tuple(label_ids.get(name, name) for name in change["remove"])
            if add or remove:
                updates[add, remove].append(identifier)
            if change["trash"]:
                trash_ids.append(identifier)
        print(f"Processando {len(plan['messages'])} mensagens existentes.", flush=True)
        for (add, remove), ids in updates.items():
            batch_modify(gmail, ids, add, remove)
            completed["messages_modified"] += len(ids)
        with ThreadPoolExecutor(max_workers=6) as workers:
            for _ in workers.map(lambda key: gmail.call("POST", f"messages/{key}/trash"), trash_ids):
                completed["messages_trashed"] += 1

        print("Verificando filtros, marcadores e mensagens pela API.", flush=True)
        final = inventory(gmail)
        save_json(report_path.with_name(report_path.stem + "-inventory.json"), final)
        final_filter_ids = {item["id"] for item in final["filters"]}
        final_signatures = {filter_key(item) for item in final["filters"]}
        missing = [name for name, item in future_filters(config, label_ids)
                   if filter_key(item) not in final_signatures]
        if missing or set(operations["remove"]) & final_filter_ids:
            raise ValueError("A verificação final encontrou filtros pendentes.")
        if set(label_ids.items()) - {(label["name"], label["id"]) for label in final["labels"]}:
            raise ValueError("A verificação final encontrou marcadores pendentes.")
        completed["unverified_messages"] = verify_messages(gmail, plan["messages"], label_ids)
        completed["server_filters_verified"] = len(list(future_filters(config, label_ids)))
        completed["mailbox_total_filters"] = len(final_filter_ids)
        completed["planned_message_changes"] = plan["dry_run"]["changes"]
    except (ApiError, ValueError) as error:
        completed["error"] = str(error)
        raise
    finally:
        save_json(report_path, completed)
        print(f"Relatório em {report_path}", flush=True)
    if completed["unverified_messages"]:
        raise ValueError(f"{len(completed['unverified_messages'])} mensagens exigem verificação.")
    print(json.dumps(completed, ensure_ascii=False, indent=2), flush=True)


def run_live(gmail, account):
    config = load_json(RULES)
    path = make_plan(gmail, account, config)
    print(f"Simulação concluída em {path}", flush=True)
    if input("Digite aplicar para executar o plano: ").strip() == "aplicar":
        apply_plan(gmail, account, config, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    authorization = parser.add_mutually_exclusive_group(required=True)
    authorization.add_argument("--client", type=Path, help="JSON de cliente OAuth Desktop")
    authorization.add_argument("--saved", action="store_true", help="Credencial do Windows")
    authorization.add_argument("--playground", action="store_true",
                               help="Recebe um token temporário em 127.0.0.1")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("connect", help="Autoriza e salva acesso renovavel no Windows")
    commands.add_parser("check", help="Verifica acesso sem modificar a conta")
    commands.add_parser("run", help="Simula e permite aplicar na mesma sessão OAuth")
    commands.add_parser("plan", help="Exporta e simula sem alterar a conta")
    apply = commands.add_parser("apply", help="Aplica uma simulação existente")
    apply.add_argument("plan", type=Path)
    args = parser.parse_args()

    if args.client and args.client.resolve().is_relative_to(RULES.parents[1].resolve()):
        parser.error("Guarde o JSON do cliente OAuth fora deste repositório.")
    connecting = args.command == "connect"
    if connecting and not args.client:
        parser.error("connect exige --client com o JSON Desktop")
    if connecting or args.saved:
        if os.name != "nt":
            parser.error("O armazenamento de credenciais requer Windows.")
        import windows_credentials as vault
        credentials = (authorize(args.client, args.account, offline=True) if connecting
                       else vault.load(args.account))
        gmail = Gmail(refresh(credentials), renew=lambda: refresh(credentials))
    else:
        token = receive_access_token() if args.playground else authorize(args.client, args.account)
        gmail = Gmail(token)
    for attempt in range(13):
        try:
            account = gmail.call("GET", "profile")["emailAddress"]
            break
        except ApiError as error:
            if not connecting or error.reason != "accessNotConfigured" or attempt == 12:
                raise
            if attempt == 0:
                print("Aguardando a ativacao da Gmail API no projeto do cliente.", flush=True)
            time.sleep(15)
    if account.casefold() != args.account.casefold():
        raise ValueError("A conta OAuth é diferente da conta solicitada.")
    if args.command in ("check", "connect"):
        current = inventory(gmail)
        if connecting:
            vault.save(account, credentials)
            print("Credencial salva no Windows.")
        print(f"API OK: {len(current['labels'])} marcadores, {len(current['filters'])} filtros.")
        return
    config = load_json(RULES)
    if args.command == "run":
        run_live(gmail, account)
    elif args.command == "plan":
        print(f"Simulação concluída em {make_plan(gmail, account, config)}")
    else:
        apply_plan(gmail, account, config, args.plan)


if __name__ == "__main__":
    try:
        main()
    except (ApiError, ValueError, KeyError, OSError) as error:
        sys.exit(str(error))
