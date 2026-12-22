import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import _validate_query  # noqa: E402


@pytest.mark.parametrize("query", [
    "SELECT 1",
    "select id from users;",
    "SELECT 'DELETE' AS word",
    "SELECT deleted_at, is_deleted FROM users",
    "SELECT `update` FROM t",
    "SELECT 1 -- DELETE later",
    "SELECT 1 # DROP",
    "SELECT 1 --",
    "/* report */ SELECT 1 /* INSERT */",
    "SELECT '/*! not a comment */'",
    "SELECT 'it''s; fine'",
    r"SELECT 'it\'s fine'",
    "SELECT 5--1",
])
def test_accepts_read_only_selects(query):
    assert _validate_query(query) is None


@pytest.mark.parametrize("query", [
    "",
    "DELETE FROM users",
    "SELECTED",
    "SELECT 1; DROP TABLE users",
    "SELECT * FROM users FOR UPDATE",
    "SELECT 1 INTO OUTFILE '/tmp/x'",
])
def test_rejects_writes(query):
    assert _validate_query(query)


@pytest.mark.parametrize("query", [
    # MySQL runs the content of executable comments.
    "SELECT 1 /*! INTO OUTFILE '/tmp/x' */",
    "SELECT 1 /*!80000 INTO OUTFILE '/tmp/x' */",
    "SELECT 1 /*M! INTO OUTFILE '/tmp/x' */",
    # `--` without whitespace after it is not a comment.
    "SELECT 5--1 INTO OUTFILE '/tmp/x'",
    # Quotes inside comments do not open a string.
    "SELECT 1 /* ' */ INTO OUTFILE '/tmp/x' /* ' */",
    "SELECT 1 -- '\n INTO OUTFILE \"/tmp/x\" -- '",
    # With NO_BACKSLASH_ESCAPES the first string ends at the backslash.
    r"SELECT 'a\' INTO OUTFILE '/tmp/x'",
])
def test_rejects_filter_bypasses(query):
    assert _validate_query(query)
