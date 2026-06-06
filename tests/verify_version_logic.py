
import sys
import os
from unittest.mock import MagicMock

# Mocking enough of the environment to test the logic
class MockModuleManager:
    def check_compatibility(self, constraints: list[dict[str, str]], target_version: str) -> bool:
        from packaging.version import parse as parse_version
        v_target = parse_version(target_version)
        for constraint in constraints:
            op = constraint.get("operator")
            ver_str = constraint.get("version")
            v_constraint = parse_version(ver_str)
            if op == "==":
                if not (v_target == v_constraint): return False
            elif op == ">=":
                if not (v_target >= v_constraint): return False
            elif op == "<=":
                if not (v_target <= v_constraint): return False
        return True

def test_logic(old_version, new_version, allow_upgrade):
    mm = MockModuleManager()
    
    # Logic from module_service.py:
    is_superior = not mm.check_compatibility(
        constraints=[{"operator": "<=", "version": old_version}],
        target_version=new_version
    )
    
    if not is_superior and not allow_upgrade:
        return False, f"La version du module ({new_version}) doit être supérieure à la version installée ({old_version})."
    
    return True, "OK"

# Test cases
cases = [
    # old, new, allow_upgrade, expected_bool
    ("1.0.0", "1.1.0", False, True),
    ("1.0.0", "1.0.0", False, False),
    ("1.1.0", "1.0.0", False, False),
    ("1.0.0", "0.9.0", False, False),
    ("1.0.0", "1.0.0", True, True),
    ("1.0.0", "0.9.0", True, True),
]

for old, new, allow, expected in cases:
    res, msg = test_logic(old, new, allow)
    print(f"Old: {old}, New: {new}, AllowUpgrade: {allow} -> Result: {res} ({msg})")
    assert res == expected, f"Failed for {old} -> {new} (allow_upgrade={allow})"

print("All tests passed!")
