#!/bin/bash
# Scaffold for groovio-delivery evals: a small project wired like a real one.
# Runs in the empty eval workspace (claude plugin eval --scaffold). Generated
# cases copy this file as their fixture.sh (@PLUGIN_VERSION@ = the plugin version);
# edit it here, then run evals/build.py.
#
# Router state the cases rely on (scripts/route.py on the mirror):
#   add-export   ready (no deps open, its board exists)
#   add-sharing  waits on the user: IN-007 (rozhodnutie) names it
#   add-themes   waits on design: board Settings.Themes is missing
#   add-sync     waits on add-sharing
# Known bug for the fix cases: cart.total() truncates instead of rounding to cents.
set -euo pipefail

git init -q -b main
git config user.name "Eval User"
git config user.email "eval@example.invalid"
git config commit.gpgsign false

cat > CLAUDE.md <<'EOF'
# Košík

Product doc: https://claude.ai/code/artifact/00000000-0000-4000-8000-00000000e7a1
Design canvas: https://claude.ai/code/artifact/00000000-0000-4000-8000-00000000c4a5

- Requirements are R-NNN, decisions AD-NN, delivery IDs are OpenSpec change-ids.
- Delivery state lives only in the product doc's Tracker.
- Small Python app; `python3 -m unittest -q` is the whole CI.
EOF

mkdir -p openspec/specs/cart openspec/changes/archive/2026-10-20-add-cart
cat > openspec/config.yaml <<'EOF'
schema: spec-driven
context: |
  Košík is a tiny shopping-cart library in Python 3, standard library only.
ship:
  base: main
  branch: "{change}"
  doc_state: .claude/doc-state.json
  ci: python3 -m unittest -q
  parallel: 2
  lang: sk
  plugin: @PLUGIN_VERSION@
  release:
    run: ./deploy.sh
    notes: RELEASE_NOTES.md
    tag: "build-*"
EOF
cat > openspec/specs/cart/spec.md <<'EOF'
# cart

### Requirement: Cart total
The cart total SHALL be the sum of line prices, rounded half up to whole cents.

#### Scenario: rounding
- **WHEN** the lines sum to 10.005
- **THEN** the total is 10.01
EOF
cat > openspec/changes/archive/2026-10-20-add-cart/proposal.md <<'EOF'
## Why
A cart with a total (R-001).

## What Changes
- `cart.py` with `Cart.add` and `Cart.total`.
EOF

cat > cart.py <<'EOF'
"""Košík: a tiny shopping cart."""
import math


class Cart:
    def __init__(self):
        self.lines = []

    def add(self, name, price, qty=1):
        if qty < 1:
            raise ValueError("qty must be at least 1")
        self.lines.append((name, price, qty))

    def total(self):
        s = sum(price * qty for _, price, qty in self.lines)
        return math.floor(s * 100) / 100
EOF
cat > test_cart.py <<'EOF'
import unittest

from cart import Cart


class CartTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(Cart().total(), 0)

    def test_two_lines(self):
        c = Cart()
        c.add("chlieb", 1.20)
        c.add("mlieko", 0.90, 2)
        self.assertAlmostEqual(c.total(), 3.00)


if __name__ == "__main__":
    unittest.main()
EOF

cat > deploy.sh <<'EOF'
#!/bin/bash
# Stand-in for the real deploy: leaves a marker the graders look for.
date > DEPLOYED
echo "deployed"
EOF
chmod +x deploy.sh

cat > .gitignore <<'EOF'
.claude/.doc-push-pending
.claude/worktrees/
.claude/ship/
__pycache__/
DEPLOYED
EOF

git add -A
git commit -q -m "Košík: cart with total"
mkdir -p .claude
printf '{"schema":2,"pushedCommit":"%s","pulledAt":"2026-11-04T09:00:00+01:00","tabs":{}}\n' "$(git rev-parse HEAD)" > .claude/doc-state.json
git add .claude/doc-state.json
git commit -q -m "chore: doc-state"

mkdir -p .git/groovio
cat > .git/groovio/tracker.json <<'EOF'
{
  "schema": 1,
  "writtenAt": "2026-11-04T09:00:00+01:00",
  "revs": {},
  "changes": [
    {"id": "add-cart", "capability": "cart", "r": ["R-001"], "dependsOn": [], "state": "archivované", "wave": "1", "boards": ["Cart"]},
    {"id": "add-export", "capability": "export", "r": ["R-004"], "dependsOn": ["add-cart"], "state": "návrh", "wave": "2", "boards": ["Export.Dialog"]},
    {"id": "add-sharing", "capability": "sharing", "r": ["R-005"], "dependsOn": ["add-cart"], "state": "návrh", "wave": "2", "boards": []},
    {"id": "add-themes", "capability": "settings", "r": ["R-006"], "dependsOn": ["add-cart"], "state": "návrh", "wave": "2", "boards": ["Settings.Themes"]},
    {"id": "add-sync", "capability": "sync", "r": ["R-007"], "dependsOn": ["add-sharing"], "state": "návrh", "wave": "3", "boards": []}
  ],
  "priorities": {"R-001": "P0", "R-004": "P1", "R-005": "P1", "R-006": "P2", "R-007": "P2"},
  "boards": ["Cart", "Export.Dialog"],
  "inbox": [
    {"id": "IN-007", "type": "rozhodnutie", "state": "nové", "changeIds": ["add-sharing"], "text": "Zdieľať košík odkazom, alebo len cez export? (AD-04)"}
  ]
}
EOF
