import ast
import collections
import pathlib
import re

root = pathlib.Path("bintu")


def read(p): return p.read_text(encoding="utf-8-sig", errors="replace")


mods = {}
for p in root.rglob("*.py"):
    try:
        mods[p] = ast.parse(read(p))
    except SyntaxError as e:
        print("SKIP", p, e)

print("== PACKAGE IMPORT GRAPH ==")
g = collections.defaultdict(set)
for p, t in mods.items():
    src = p.relative_to(root).parts[0].replace(".py", "")
    for n in ast.walk(t):
        names = [n.module] if isinstance(n, ast.ImportFrom) and n.module else []
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        for m in names:
            if m.startswith("bintu."):
                dst = m.split(".")[1]
                if dst != src:
                    g[src].add(dst)
for k in sorted(g):
    print(f"{k:14} -> {', '.join(sorted(g[k]))}")

print("\n== REST ROUTES ==")
for p, t in mods.items():
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get","post","put","delete","patch") and d.args and isinstance(d.args[0], ast.Constant):
                    print(f"{d.func.attr.upper():6} {d.args[0].value!s:40} {p}:{n.lineno} {n.name}")

print("\n== MCP ACTIONS ==")
for p in (root/"mcp").glob("*.py"):
    for i, ln in enumerate(read(p).splitlines(), 1):
        if re.search(r'"(add_knowledge|ask_knowledge|manage_knowledge|assist|knowledge)"|action ==|operation ==', ln):
            print(f"{p}:{i}: {ln.strip()[:110]}")

print("\n== CLASSES AND FUNCTIONS: rag/ and mcp/assistant.py ==")
for p in sorted((root/"rag").glob("*.py")) + [root/"mcp"/"assistant.py"]:
    if p not in mods:
        continue
    print(f"\n-- {p} --")
    for n in mods[p].body:
        if isinstance(n, ast.ClassDef):
            print(f"class {n.name}  ({n.lineno})")
            for f in n.body:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    print(f"    def {f.name}  ({f.lineno})")
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            print(f"def {n.name}  ({n.lineno})")

print("\n== SUPABASE TABLES AND RPCS ==")
for p in root.rglob("*.py"):
    for i, ln in enumerate(read(p).splitlines(), 1):
        for m in re.finditer(r'\.(?:table|from_)\(\s*["\'](\w+)["\']|\.rpc\(\s*["\'](\w+)["\']', ln):
            print(f"{p}:{i}: {m.group(0)}")

print("\n== ENV FLAGS ==")
for p in root.rglob("*.py"):
    for i, ln in enumerate(read(p).splitlines(), 1):
        for m in re.finditer(r'environ(?:\.get)?\(\s*["\']([A-Z0-9_]{4,})', ln):
            print(f"{m.group(1):32} {p}:{i}")
