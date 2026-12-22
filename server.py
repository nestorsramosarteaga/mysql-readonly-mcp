import os
import json
import re
from typing import Optional
import aiomysql
from pydantic import Field
from mcp.server.mcpserver import MCPServer
from dotenv import load_dotenv

load_dotenv()

mcp = MCPServer(os.getenv("MCP_SERVER_NAME", "mysql-server"))

_pool: Optional[aiomysql.Pool] = None

# --- Query validation -------------------------------------------------------
# This filter is a second barrier. The main one is a MySQL user that only has
# the SELECT privilege (see README).
#
# Literals and comments are recognised in a single left-to-right pass, as MySQL
# does: a quote inside a comment does not open a string, and a comment marker
# inside a string does not open a comment. Literals are blanked, so
# `SELECT 'DELETE' AS word` is accepted, and keywords match as whole words, so
# identifiers such as `deleted_at` are accepted too.
_COMMENT = (
    r"(?P<executable>/\*M?!)"  # /*! ... */ and /*M! ... */ are run as SQL
    r"|(?P<comment>/\*.*?\*/"
    r"|--(?=[\s\x00-\x1f]|\Z)[^\n]*"  # `5--1` is arithmetic, not a comment
    r"|\#[^\n]*)"
)
_BACKTICK = r"`(?:``|[^`])*`"
# Whether a backslash escapes a quote depends on the server's sql_mode
# (NO_BACKSLASH_ESCAPES), so a query must be safe under both readings.
_SCANNERS = (
    re.compile(
        r"'(?:''|\\.|[^'\\])*'|\"(?:\"\"|\\.|[^\"\\])*\"|"
        + _BACKTICK + "|" + _COMMENT,
        re.DOTALL,
    ),
    re.compile(
        r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|" + _BACKTICK + "|" + _COMMENT,
        re.DOTALL,
    ),
)
_FORBIDDEN_KEYWORDS = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|REPLACE|DROP|TRUNCATE|ALTER|CREATE|RENAME|"
    r"GRANT|REVOKE|CALL|EXECUTE|PREPARE|DEALLOCATE|LOCK|UNLOCK|HANDLER|DO|SET|"
    r"BEGIN|COMMIT|ROLLBACK|SAVEPOINT|INTO)\b",
    re.IGNORECASE,
)


def _blank(match: re.Match) -> str:
    if match.group("executable"):
        return match.group(0)
    return " " if match.group("comment") else "''"


def _validate_query(query: str) -> Optional[str]:
    """Returns an error message when the query is not a single read-only SELECT."""
    for scanner in _SCANNERS:
        if any(m.group("executable") for m in scanner.finditer(query)):
            return "Executable comments (/*! ... */) are not allowed."

        cleaned = scanner.sub(_blank, query).strip()
        statement = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
        if ";" in statement:
            return "Multiple statements are not allowed."
        if not re.match(r"SELECT\b", statement, re.IGNORECASE):
            return "Only SELECT queries are allowed for security reasons."

        match = _FORBIDDEN_KEYWORDS.search(statement)
        if match:
            return (
                "Destructive or write operations are not allowed "
                f"(found: {match.group(0).upper()})."
            )
    return None


async def get_pool() -> aiomysql.Pool:
    global _pool
    if _pool is None:
        _pool = await aiomysql.create_pool(
            host=os.getenv("MYSQL_HOST", "localhost"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.getenv("MYSQL_USER"),
            password=os.getenv("MYSQL_PASSWORD"),
            db=os.getenv("MYSQL_DATABASE"),
            minsize=1,
            maxsize=int(os.getenv("MYSQL_POOL_SIZE", "5")),
            autocommit=True,
            # Defense in depth: MySQL rejects table writes even if one bypasses
            # the query filter. It does not stop SELECT ... INTO OUTFILE: that
            # depends on the FILE privilege, which the MySQL user must not have.
            init_command="SET SESSION TRANSACTION READ ONLY",
        )
    return _pool


@mcp.tool()
async def list_tables() -> str:
    """Returns the list of tables in the configured database."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """, (os.getenv("MYSQL_DATABASE"),))
            rows = await cur.fetchall()
    return json.dumps([r[0] for r in rows], indent=2)


@mcp.tool()
async def describe_table(
    table_name: str = Field(..., description="Name of the table to describe")
) -> str:
    """Returns the structure (columns, types, nullability) of a table."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("""
                SELECT column_name, data_type, is_nullable, column_key, column_default, extra
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position;
            """, (os.getenv("MYSQL_DATABASE"), table_name))
            rows = await cur.fetchall()
    if not rows:
        return f"Table '{table_name}' not found."
    return json.dumps(rows, indent=2, default=str)


@mcp.tool()
async def run_query(
    query: str = Field(..., description="SQL query (only SELECT allowed)"),
    limit: int = Field(100, description="Maximum rows to return")
) -> str:
    """Executes a read-only SQL query and returns the results as JSON."""
    error = _validate_query(query)
    if error:
        return error

    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            try:
                await cur.execute(query)
                rows = await cur.fetchmany(limit)
                return json.dumps(rows, indent=2, default=str)
            except aiomysql.Error as e:
                return f"Error MySQL: {str(e)}"



