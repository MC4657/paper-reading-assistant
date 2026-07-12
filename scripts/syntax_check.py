"""语法审核脚本 — 检查所有 Python 脚本的语法错误"""
import py_compile
import os
import sys

root = os.path.join(os.path.dirname(__file__), "..", "backend")
errors = []

for dp, dn, fn in os.walk(root):
    for f in fn:
        if f.endswith('.py'):
            full = os.path.join(dp, f)
            try:
                py_compile.compile(full, doraise=True)
            except py_compile.PyCompileError as e:
                errors.append(f"{full}: {e}")

print(f"扫描 {root}")
if errors:
    print(f"\n发现 {len(errors)} 个语法错误:")
    for e in errors:
        print(f"  {e}")
    sys.exit(1)
else:
    print("所有文件语法检查通过")
    sys.exit(0)