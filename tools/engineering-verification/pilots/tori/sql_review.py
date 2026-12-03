"""Classify PostgreSQL statements from the exact Tori source without applying them."""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from pglast import ast, get_postgresql_version, parse_sql
from pglast.parser import ParseError
from pglast.visitors import Visitor

from database_inventory import inventory
from verify_source import git


_PARSER = (17, 7)
_MAX_BYTES = 2 * 1024 * 1024
_ROLE_CHANGES = (ast.CreateRoleStmt, ast.AlterRoleStmt, ast.AlterRoleSetStmt, ast.DropRoleStmt)
_PRIVILEGE_CHANGES = (ast.GrantStmt, ast.GrantRoleStmt, ast.AlterDefaultPrivilegesStmt)
_POLICY_CHANGES = (ast.CreatePolicyStmt, ast.AlterPolicyStmt)
_DATA_WRITES = (ast.InsertStmt, ast.UpdateStmt, ast.DeleteStmt, ast.MergeStmt, ast.TruncateStmt)
_EXTERNAL_SCHEMAS = {"net", "cron"}
_SERVICE_SCHEMAS = {"auth", "storage", "vault"}
_TAP = {"plan", "no_plan", "finish"}
_RLS_TRANSITIONS = {
    "AT_EnableRowSecurity": "rls_enabled",
    "AT_DisableRowSecurity": "rls_disabled",
    "AT_ForceRowSecurity": "rls_forced",
    "AT_NoForceRowSecurity": "rls_force_removed",
}
_DDL_REVIEW = {"AT_DropColumn", "AT_DropConstraint", "AT_AlterColumnType", "AT_DropNotNull"}


class SqlReviewBlocked(ValueError):
    """A stable report failure for unavailable or mismatched source inputs."""


class Calls(Visitor):
    def __init__(self):
        super().__init__()
        self.prerequisites = set()
        self.tap_calls = Counter()

    def visit_FuncCall(self, _ancestors, node):
        parts = [part.sval for part in node.funcname if isinstance(part, ast.String)]
        if len(parts) == 2 and parts[0] in _EXTERNAL_SCHEMAS:
            self.prerequisites.add("review_" + parts[0] + "_calls")
        if len(parts) == 2 and parts[0] in _SERVICE_SCHEMAS:
            self.prerequisites.add("schema_" + parts[0])
        if parts and (len(parts) == 1 or (len(parts) == 2 and parts[0] in {"public", "extensions"})):
            if parts[-1] in _TAP:
                self.tap_calls[parts[-1]] += 1

    def visit_RangeVar(self, _ancestors, node):
        if node.schemaname in _SERVICE_SCHEMAS:
            self.prerequisites.add("schema_" + node.schemaname)


def _flags(statement):
    flags = set()
    if isinstance(statement, _ROLE_CHANGES):
        flags.add("role_change")
    if isinstance(statement, _PRIVILEGE_CHANGES):
        flags.add("privilege_change")
    if isinstance(statement, _POLICY_CHANGES):
        flags.add("rls_policy_change")
    if isinstance(statement, _DATA_WRITES):
        flags.add("data_write")
    if isinstance(statement, (ast.DropStmt, ast.TruncateStmt)):
        flags.add("object_drop_or_truncate")
        if isinstance(statement, ast.DropStmt) and statement.removeType.name == "OBJECT_POLICY":
            flags.add("rls_policy_change")
    if isinstance(statement, ast.AlterTableStmt):
        for action in statement.cmds:
            name = action.subtype.name
            if name in _RLS_TRANSITIONS:
                flags.add(_RLS_TRANSITIONS[name])
            if name in _DDL_REVIEW:
                flags.add("constraint_or_column_change")
            if name == "AT_DisableTrig":
                flags.add("trigger_disabled")
    if isinstance(statement, (ast.CreateFunctionStmt, ast.AlterFunctionStmt)):
        options = statement.options if isinstance(statement, ast.CreateFunctionStmt) else statement.actions
        if isinstance(statement, ast.CreateFunctionStmt):
            flags.add("routine_definition_requires_review")
        if any(option.defname == "security" and getattr(option.arg, "boolval", False)
               for option in options or ()):
            flags.add("security_definer")
    if isinstance(statement, ast.DoStmt):
        flags.add("procedural_block_requires_review")
    if isinstance(statement, ast.CopyStmt) and (statement.is_program or statement.filename is not None):
        flags.add("copy_external_io")
    if isinstance(statement, ast.VariableSetStmt) and statement.name in {"session_replication_role", "row_security"}:
        flags.add("enforcement_setting_change")
    return flags


def describe_ast(raw):
    """Report top-level grammar together with review cues from visible AST nodes."""
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_BYTES:
        raise SqlReviewBlocked("SQL_PARSE_INPUT_LIMIT")
    try:
        text = raw.decode("utf-8")
        if "\x00" in text:
            raise SqlReviewBlocked("SQL_PARSE_INVALID_TEXT")
        parsed = parse_sql(text)
    except UnicodeError as exc:
        raise SqlReviewBlocked("SQL_PARSE_INVALID_TEXT") from exc
    except ParseError:
        return {"parse_status": "SQL_PARSE_ERROR", "statements": 0}
    if not parsed:
        return {"parse_status": "SQL_EMPTY_AST", "statements": 0}

    types, transactions, taps = Counter(), Counter(), Counter()
    flags = defaultdict(list)
    extensions, prerequisites = set(), set()
    for ordinal, raw_statement in enumerate(parsed, 1):
        statement = raw_statement.stmt
        types[type(statement).__name__] += 1
        if isinstance(statement, ast.CreateExtensionStmt):
            extensions.add(statement.extname)
        if isinstance(statement, ast.TransactionStmt):
            transactions[statement.kind.name] += 1
        visitor = Calls()
        visitor(statement)
        prerequisites.update(visitor.prerequisites)
        taps.update(visitor.tap_calls)
        for flag in _flags(statement):
            flags[flag].append(ordinal)
    return {
        "parse_status": "SQL_AST_OBSERVED", "statements": len(parsed),
        "statement_types": dict(sorted(types.items())), "review_statement_ordinals": dict(sorted(flags.items())),
        "extensions_declared": sorted(extensions), "visible_prerequisites": sorted(prerequisites),
        "transaction_controls": dict(sorted(transactions.items())), "pgtap_call_markers": dict(sorted(taps.items())),
    }


def review(repo):
    if get_postgresql_version() != _PARSER:
        raise SqlReviewBlocked("SQL_PARSER_VERSION_MISMATCH")
    source = inventory(repo)
    files = []
    for row in source["files"]:
        raw = git(repo, "cat-file", "blob", row["blob"])
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise SqlReviewBlocked("SQL_SOURCE_HASH_MISMATCH")
        files.append({"path": row["path"], "kind": row["kind"], "source_sha256": row["sha256"],
                      **describe_ast(raw), "review_status": "REVIEW_REQUIRED"})
    parsed = sum(row["parse_status"] == "SQL_AST_OBSERVED" for row in files)
    review_counts = Counter(flag for row in files for flag in row.get("review_statement_ordinals", {}))
    return {
        "schema_version": 1, "target": source["target"], "parser": {"tool": "pglast", "version": "7.25",
                                                                     "postgres_version": list(_PARSER)},
        "input_counts": source["counts"], "source_input_bytes": source["total_bytes"], "files_parsed": parsed,
        "total_statements": sum(row["statements"] for row in files),
        "parse_result_counts": dict(sorted(Counter(row["parse_status"] for row in files).items())),
        "review_file_counts": dict(sorted(review_counts.items())),
        "pgtap_begin_rollback_files": sum(row["kind"] == "pgtap_candidate"
            and bool(row.get("transaction_controls", {}).get("TRANS_STMT_BEGIN"))
            and bool(row.get("transaction_controls", {}).get("TRANS_STMT_ROLLBACK")) for row in files),
        "files": files, "status": "SQL_STATIC_REVIEW_OBSERVED" if parsed == len(files) else "SQL_STATIC_REVIEW_BLOCKED",
        "semantic_review_complete": False, "target_status": "NOT_TESTED",
        "target_sql_executed": False, "execution_authorized": False, "release_authorized": False,
    }


if __name__ == "__main__":
    report = review(Path(sys.argv[1]))
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    sys.exit(0 if report["status"] == "SQL_STATIC_REVIEW_OBSERVED" else 2)
