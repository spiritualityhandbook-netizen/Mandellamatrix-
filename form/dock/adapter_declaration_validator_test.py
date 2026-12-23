#!/usr/bin/env python3
"""Tranche 14 (A15-07 remainder): declaration validator bound sanity.

Failing-first at main 36a5211: timeout_s=-5/0/True/NaN/inf,
max_payload_chars=-1/0/True, side_effects=["teleport"] or [],
duplicate capability names, max_per_session="lots"/-1/0,
receipts.fields=[]/missing, verification.method="app_say_so",
class=True, commit_class="yes" all validated ok. A declaration is
the published contract for a door; nonsense bounds or unnamed
receipt fields must refuse at the schema door, not publish.

Evidence class: UNIT_SYNTHETIC (pure validator) + INTEGRATION
(filesystem declaration + registry register refusal, isolated state).
"""
import copy
import os
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

RESULTS = []


def _rec(name, cond, detail=""):
    RESULTS.append((name, bool(cond), str(detail)[:220]))


def main():
    from form.dock.adapters import AdapterRegistry, filesystem_declaration
    from form.dock.manifest import validate_adapter_declaration

    def verdict(mutate):
        decl = filesystem_declaration()
        mutate(decl)
        return validate_adapter_declaration(decl)

    def refused(name, mutate):
        v = verdict(mutate)
        _rec(name, not v["ok"] and bool(v["errors"]), v["errors"])

    # Controls: shipped declarations still validate.
    _rec("control.filesystem_decl_valid",
         validate_adapter_declaration(filesystem_declaration())["ok"])
    mail = filesystem_declaration()
    mail.update(adapter_id="mail.generic", version="1.0.0")
    mail["provider"] = {"name": "example-mail", "kind": "mcp",
                        "license": "MIT", "terms_checked": "2026-12-19"}
    mail["capabilities"] = [{
        "name": "send_message", "serves_dells": [95, 44],
        "commit_class": True,
        "permissions": {"requires": "owner_approval_per_action",
                        "grant_scope": "mail.send", "max_per_session": 20},
        "inputs": {"type": "object", "required": ["to"],
                   "additionalProperties": False},
        "outputs": {"type": "object", "required": ["message_id"],
                    "additionalProperties": False},
        "side_effects": ["external_send", "irreversible"],
        "verification": {"method": "read_back", "how": "fetch by id"},
        "failure": {"modes": ["auth_expired"],
                    "state_left_behind": "unknown"},
        "recovery": {"kind": "none_irreversible",
                     "compensation": "correction send"},
        "bounds": {"timeout_s": 30, "max_payload_chars": 100000},
    }]
    mail["receipts"] = {"every_call": True,
                        "fields": ["adapter_id", "capability", "outcome"]}
    _rec("control.mail_decl_valid",
         validate_adapter_declaration(copy.deepcopy(mail))["ok"],
         validate_adapter_declaration(copy.deepcopy(mail))["errors"])

    cap0 = lambda d: d["capabilities"][0]  # noqa: E731
    # Bounds sanity (A15-07).
    for label, value in [("neg", -5), ("zero", 0), ("bool", True),
                         ("nan", float("nan")), ("inf", float("inf")),
                         ("str", "5"), ("absurd", 10 ** 9)]:
        refused(f"bounds.timeout_{label}_refused",
                lambda d, v=value: cap0(d)["bounds"].update(timeout_s=v))
    for label, value in [("neg", -1), ("zero", 0), ("bool", True),
                         ("float", 1.5), ("str", "10"),
                         ("absurd", 10 ** 12)]:
        refused(f"bounds.payload_{label}_refused",
                lambda d, v=value: cap0(d)["bounds"].update(
                    max_payload_chars=v))
    refused("bounds.extra_key_refused",
            lambda d: cap0(d)["bounds"].update(extra=1))
    refused("bounds.missing_key_refused",
            lambda d: cap0(d)["bounds"].pop("timeout_s"))

    # Side effects: enumerated vocabulary, non-empty, no duplicates,
    # read_only/none never combined with an acting effect.
    refused("side_effects.teleport_refused",
            lambda d: cap0(d).update(side_effects=["teleport"]))
    refused("side_effects.empty_refused",
            lambda d: cap0(d).update(side_effects=[]))
    refused("side_effects.duplicate_refused",
            lambda d: cap0(d).update(
                side_effects=["read_only", "read_only"]))
    refused("side_effects.read_only_plus_send_refused",
            lambda d: cap0(d).update(
                side_effects=["read_only", "external_send"]))
    _rec("side_effects.external_read_plus_send_valid",
         verdict(lambda d: cap0(d).update(
             side_effects=["external_read", "external_send"]))["ok"])
    _rec("decl.version_semver_build_valid",
         verdict(lambda d: d.update(version="2.0.0+build"))["ok"])
    refused("side_effects.non_string_refused",
            lambda d: cap0(d).update(side_effects=[1]))

    # Capability identity.
    refused("caps.duplicate_name_refused",
            lambda d: d["capabilities"][1].update(name="list_directory"))
    refused("caps.serves_duplicate_refused",
            lambda d: cap0(d).update(serves_dells=[9, 9]))
    refused("caps.commit_class_non_bool_refused",
            lambda d: cap0(d).update(commit_class="yes"))
    refused("caps.irreversible_without_commit_refused",
            lambda d: cap0(d).update(
                side_effects=["external_send", "irreversible"],
                commit_class=False))

    # Permissions.
    refused("perms.max_per_session_str_refused",
            lambda d: cap0(d)["permissions"].update(max_per_session="lots"))
    refused("perms.max_per_session_neg_refused",
            lambda d: cap0(d)["permissions"].update(max_per_session=-1))
    refused("perms.max_per_session_zero_refused",
            lambda d: cap0(d)["permissions"].update(max_per_session=0))
    refused("perms.max_per_session_bool_refused",
            lambda d: cap0(d)["permissions"].update(max_per_session=True))
    refused("perms.unknown_key_refused",
            lambda d: cap0(d)["permissions"].update(sudo=True))
    refused("perms.grant_scope_empty_refused",
            lambda d: cap0(d)["permissions"].update(grant_scope=""))

    # Receipts declaration: fields named, non-empty, unique, and the
    # minimum identity of a receipt (adapter/capability/outcome).
    refused("receipts.fields_empty_refused",
            lambda d: d["receipts"].update(fields=[]))
    refused("receipts.fields_missing_refused",
            lambda d: d["receipts"].pop("fields"))
    refused("receipts.fields_no_outcome_refused",
            lambda d: d["receipts"].update(
                fields=["adapter_id", "capability"]))
    refused("receipts.fields_duplicate_refused",
            lambda d: d["receipts"].update(
                fields=["adapter_id", "capability", "outcome", "outcome"]))
    refused("receipts.extra_key_refused",
            lambda d: d["receipts"].update(sampled=True))

    # Verification / failure / recovery shape.
    refused("verification.app_say_so_refused",
            lambda d: cap0(d)["verification"].update(method="app_say_so"))
    refused("verification.self_report_refused",
            lambda d: cap0(d)["verification"].update(method="self_report"))
    refused("verification.how_empty_refused",
            lambda d: cap0(d)["verification"].update(how="  "))
    refused("failure.modes_non_string_refused",
            lambda d: cap0(d)["failure"].update(modes=[1]))
    refused("failure.modes_duplicate_refused",
            lambda d: cap0(d)["failure"].update(modes=["x", "x"]))
    refused("recovery.kind_unknown_refused",
            lambda d: cap0(d)["recovery"].update(kind="teleport"))

    # IO schemas: required is a list of unique field names.
    refused("io.required_string_refused",
            lambda d: cap0(d)["inputs"].update(required="path"))
    refused("io.required_duplicate_refused",
            lambda d: cap0(d)["inputs"].update(required=["path", "path"]))
    refused("io.unknown_schema_key_refused",
            lambda d: cap0(d)["inputs"].update(pattern=".*"))

    # Top-level / provider / credentials shape.
    refused("decl.class_bool_refused", lambda d: d.update(**{"class": True}))
    refused("decl.adapter_id_whitespace_refused",
            lambda d: d.update(adapter_id="fs readonly"))
    refused("decl.version_empty_refused", lambda d: d.update(version=""))
    refused("provider.extra_key_refused",
            lambda d: d["provider"].update(extra="x"))
    refused("provider.terms_checked_not_date_refused",
            lambda d: d["provider"].update(terms_checked="recently"))
    refused("provider.name_non_string_refused",
            lambda d: d["provider"].update(name=7))
    refused("credentials.never_in_duplicate_refused",
            lambda d: d["credentials"].update(
                never_in=["receipts", "receipts"]))
    refused("credentials.extra_key_refused",
            lambda d: d["credentials"].update(key="hunter2"))

    # Tranche 25 (Adaeze HOLD #580): unhashable enum values refuse
    # named, never raw TypeError from frozenset membership.
    refused("perms.requires_list_refused",
            lambda d: cap0(d)["permissions"].update(requires=[]))
    refused("perms.requires_dict_refused",
            lambda d: cap0(d)["permissions"].update(requires={}))
    refused("recovery.kind_list_refused",
            lambda d: cap0(d)["recovery"].update(kind=[]))
    refused("recovery.kind_dict_refused",
            lambda d: cap0(d)["recovery"].update(kind={"x": 1}))
    # Sibling sites verified refusing cleanly, pinned:
    refused("provider.kind_list_refused",
            lambda d: d["provider"].update(kind=[]))
    refused("verification.method_list_refused",
            lambda d: cap0(d)["verification"].update(method=[]))
    refused("decl.mixed_type_top_keys_refused",
            lambda d: d.update({1: "x"}))

    # Integration: nonsense declaration refuses at register, receipted,
    # nothing persisted as a servable door (isolated state).
    with tempfile.TemporaryDirectory(prefix="t14-validator-") as base:
        root = os.path.join(base, "root")
        state = os.path.join(base, "state")
        os.makedirs(root)
        os.makedirs(state)
        with open(os.path.join(root, "ok.txt"), "w") as fh:
            fh.write("OK")
        from form.dock.adapters import FilesystemReadOnlyAdapter
        adapter = FilesystemReadOnlyAdapter(root)
        decl = adapter.declaration()
        decl["capabilities"][0]["bounds"]["timeout_s"] = -5
        reg = AdapterRegistry("ace", state)
        out = reg.register(decl, adapter=adapter)
        _rec("register.nonsense_bounds_refused_typed",
             not out.get("ok")
             and out["refusal"]["kind"] == "declaration_rejected",
             out.get("refusal"))
        _rec("register.nothing_published",
             reg.list_adapters().get("adapters") == [])
        _rec("register.refusal_receipted",
             len(reg.receipts()["receipts"]) == 1)

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'} {name}"
              + (f" :: {detail}" if detail and not ok else ""))
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)}")
    return 1 if failed else 0



def smoke():
    return main() == 0


if __name__ == "__main__":
    sys.exit(main())
