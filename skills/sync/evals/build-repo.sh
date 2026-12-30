#!/usr/bin/env bash
# Builds a small synthetic repository for the sync evals in the current directory.
# Usage: build-repo.sh full|no-dtb|dirty
set -eu
variant=${1:-full}
plugin=$(cd "$(dirname "$0")/../../.." && pwd)

git init -q -b main .
git config user.name "Eval"
git config user.email "eval@example.com"
git config commit.gpgsign false

mkdir -p shop tests
cat > CLAUDE.md <<'EOF'
# shop

A small order service. Write in English.

- Run the tests with `uv run pytest`.
EOF
cat > shop/__init__.py <<'EOF'
EOF
cat > shop/orders.py <<'EOF'
import os
from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(Enum):
    OPEN = "open"
    PAID = "paid"
    SHIPPED = "shipped"


@dataclass
class Order:
    items: list[float] = field(default_factory=list)
    status: OrderStatus = OrderStatus.OPEN

    def total(self) -> float:
        tax = float(os.environ.get("TAX_RATE", "0.1"))
        return sum(self.items) * (1 + tax)

    def pay(self) -> None:
        if self.status is not OrderStatus.OPEN:
            raise ValueError("only an open order can be paid")
        self.status = OrderStatus.PAID
EOF
cat > tests/test_orders.py <<'EOF'
from shop.orders import Order


def test_total_applies_tax(monkeypatch):
    monkeypatch.setenv("TAX_RATE", "0.2")
    assert Order(items=[10.0]).total() == 12.0
EOF
git add -A && git commit -q -m "feat(orders): add orders"

if [ "$variant" = "no-dtb" ]; then
  exit 0
fi

base=$(git rev-parse HEAD)
mkdir -p .dtb
cat > .dtb/GLOSSARY.md <<EOF
# Glossary

| Code | Term | Where | Meaning |
| --- | --- | --- | --- |
| \`Order\` | order | \`shop/orders.py\` | What a customer bought. |
| \`OrderStatus\` | order status | \`shop/orders.py\` | Where an order is in its lifecycle. |

<!-- dtb: based on $base -->
EOF
cat > .dtb/DOMAIN.md <<EOF
# Domain

An order service.

## Models

### Order (\`Order\`)

- **What:** what a customer bought.
- **Attributes that matter:** \`items\`, \`status\`.
- **Where:** \`shop/orders.py\`: \`Order\`.

## Lifecycle

OPEN → PAID (\`Order.pay\`) → SHIPPED.

## Rules

1. **Only an open order can be paid.** \`shop/orders.py\`: \`Order.pay\`.

<!-- dtb: based on $base -->
EOF
cat > .dtb/ARCHITECTURE.md <<EOF
# Architecture

One package, \`shop\`.

## Modules

| Path | Role |
| --- | --- |
| \`shop/orders.py\` | Orders and their status. |

## Dependencies

\`shop/orders.py\` imports only the standard library.

## Flows

Create an order, pay it.

## Technical invariants

1. **No I/O in \`shop/\`.** Configuration comes in from the caller.

<!-- dtb: based on $base -->
EOF
{
  printf '# Code style\n\nThe `dtb` presets copied whole (principles.md, python.md), then this repository'"'"'s rules and the divergences of the current code. Where a repository rule and a preset conflict, the preset wins.\n\n'
  cat "$plugin/presets/codestyle/principles.md" "$plugin/presets/codestyle/python.md"
  cat <<EOF

# Repository rules

- Tests run with \`uv run pytest\` (\`CLAUDE.md\`).

# Divergences from the current code

| # | Group | Rule | What the code does | Where |
| --- | --- | --- | --- | --- |
| 1 | tests: inject instead of patching | Inject, don't patch (\`python.md\`, *Idioms*) | \`monkeypatch.setenv\` of \`TAX_RATE\` | \`tests/test_orders.py\` |
| 2 | orders: pass the tax rate in | No I/O in \`shop/\` (\`ARCHITECTURE.md\`) | \`os.environ\` read in \`Order.total\` | \`shop/orders.py\`: \`Order.total\` |

<!-- dtb: based on $base -->
EOF
} > .dtb/CODESTYLE.md
git add -A && git commit -q -m "docs: add .dtb"

# What came in after .dtb/
cat > shop/orders.py <<'EOF'
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class OrderStatus(Enum):
    OPEN = "open"
    PAID = "paid"
    SHIPPED = "shipped"


@dataclass
class Order:
    items: list[Decimal] = field(default_factory=list)
    status: OrderStatus = OrderStatus.OPEN

    def total(self, tax_rate: Decimal) -> Decimal:
        return (sum(self.items, Decimal(0)) * (1 + tax_rate)).quantize(Decimal("0.01"))

    def pay(self) -> None:
        if self.status is not OrderStatus.OPEN:
            raise ValueError("only an open order can be paid")
        self.status = OrderStatus.PAID
EOF
cat > tests/test_orders.py <<'EOF'
from decimal import Decimal

from shop.orders import Order


def test_total_applies_tax():
    assert Order(items=[Decimal("10.10")]).total(Decimal("0.2")) == Decimal("12.12")
EOF
git add -A && git commit -q -m "fix(orders): compute totals in Decimal and take the tax rate as an argument

Float totals were off by a cent (10.10 * 1.2). Money is Decimal from now on.
The tax rate comes in from the caller instead of the environment."

cat > shop/invoices.py <<'EOF'
from dataclasses import dataclass
from decimal import Decimal

from shop.orders import Order, OrderStatus


@dataclass(frozen=True)
class Invoice:
    order: Order
    amount: Decimal


def issue(order: Order, tax_rate: Decimal) -> Invoice:
    if order.status is not OrderStatus.PAID:
        raise ValueError("an invoice is issued only for a paid order")
    return Invoice(order=order, amount=order.total(tax_rate))
EOF
git add -A && git commit -q -m "feat(invoices): issue an invoice for a paid order"

python3 - <<'EOF'
p = "shop/orders.py"
s = open(p).read()
s = s.replace('    SHIPPED = "shipped"\n', '    SHIPPED = "shipped"\n    CANCELLED = "cancelled"\n')
s += '''
    def cancel(self) -> None:
        if self.status is OrderStatus.SHIPPED:
            raise ValueError("a shipped order can't be cancelled")
        self.status = OrderStatus.CANCELLED
'''
open(p, "w").write(s)
EOF
git add -A && git commit -q -m "feat(orders): cancel an order before it ships"

if [ "$variant" = "dirty" ]; then
  printf '\n- Someone was editing this by hand.\n' >> .dtb/GLOSSARY.md
fi
