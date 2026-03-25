from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from flask import Flask, g, redirect, render_template_string, request, url_for, flash

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "prop_firm_dashboard_web.db"

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

COLORS = {
    "bg": "#0b0b0c",
    "sidebar": "#070708",
    "panel": "#161719",
    "border": "#2a2c31",
    "text": "#f2f2f2",
    "muted": "#9fa4ad",
    "green": "#2fd27d",
    "red": "#ff6b63",
    "accent": "#28d7c5",
    "button": "#23262b",
    "button_hover": "#2a2e34",
    "input": "#111214",
    "list_bg": "#0f1012",
    "selected_bg": "#1b1d20",
}

FIRM_OPTIONS = ["Alpha Capital Group", "FTMO", "QT Funded"]
ACCOUNT_TYPE_OPTIONS = ["Evaluation", "Live"]
PHASE_OPTIONS = [
    "Phase 1",
    "Phase 2",
    "Live",
    "Funded",
    "Stage 1",
    "Stage 2",
    "Challenge",
    "Verification",
]


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_FILE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_: Any) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = sqlite3.connect(DB_FILE)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            firm TEXT NOT NULL,
            phase TEXT NOT NULL,
            account_type TEXT NOT NULL,
            starting_balance REAL NOT NULL,
            balance REAL NOT NULL,
            max_drawdown_balance REAL NOT NULL,
            profit_target REAL NOT NULL
        )
        """
    )
    existing = db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
    if existing == 0:
        defaults = [
            {
                "name": "QT Funded - Stage 2 - 50,000",
                "firm": "QT Funded",
                "phase": "Stage 2",
                "account_type": "Evaluation",
                "starting_balance": 50000.00,
                "balance": 48452.66,
                "max_drawdown_balance": 45000.00,
                "profit_target": 2500.00,
            },
            {
                "name": "FTMO - Phase 1 - 100,000",
                "firm": "FTMO",
                "phase": "Phase 1",
                "account_type": "Evaluation",
                "starting_balance": 100000.00,
                "balance": 94767.76,
                "max_drawdown_balance": 90000.00,
                "profit_target": 10000.00,
            },
            {
                "name": "FTMO - Phase 2 - 100,000",
                "firm": "FTMO",
                "phase": "Phase 2",
                "account_type": "Evaluation",
                "starting_balance": 100000.00,
                "balance": 101000.00,
                "max_drawdown_balance": 90000.00,
                "profit_target": 5000.00,
            },
            {
                "name": "Alpha Capital Group - Live - 50,000",
                "firm": "Alpha Capital Group",
                "phase": "Live",
                "account_type": "Live",
                "starting_balance": 50000.00,
                "balance": 51220.00,
                "max_drawdown_balance": 47500.00,
                "profit_target": 0.00,
            },
        ]
        for account in defaults:
            db.execute(
                """
                INSERT INTO accounts (
                    name, firm, phase, account_type,
                    starting_balance, balance, max_drawdown_balance, profit_target
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account["name"],
                    account["firm"],
                    account["phase"],
                    account["account_type"],
                    account["starting_balance"],
                    account["balance"],
                    account["max_drawdown_balance"],
                    account["profit_target"],
                ),
            )
    db.commit()
    db.close()


def format_whole_number(value: float) -> str:
    return f"{value:,.0f}"


def format_money(value: float) -> str:
    return f"{value:,.2f}"


def parse_money(value: str) -> float:
    return float(value.replace(",", "").strip())


def auto_generate_account_name(firm: str, phase: str, starting_balance: float) -> str:
    return f"{firm} - {phase} - {format_whole_number(starting_balance)}"


def calculate_percent_change(account: sqlite3.Row | dict[str, Any]) -> float:
    start = float(account["starting_balance"])
    balance = float(account["balance"])
    if start == 0:
        return 0.0
    return ((balance - start) / start) * 100


def fetch_accounts() -> list[sqlite3.Row]:
    db = get_db()
    return db.execute("SELECT * FROM accounts ORDER BY account_type, id").fetchall()


def fetch_account(account_id: int) -> sqlite3.Row | None:
    db = get_db()
    return db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()


TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Prop Firm Dashboard</title>
  <style>
    :root {
      --bg: {{ colors.bg }};
      --sidebar: {{ colors.sidebar }};
      --panel: {{ colors.panel }};
      --border: {{ colors.border }};
      --text: {{ colors.text }};
      --muted: {{ colors.muted }};
      --green: {{ colors.green }};
      --red: {{ colors.red }};
      --accent: {{ colors.accent }};
      --button: {{ colors.button }};
      --button-hover: {{ colors.button_hover }};
      --input: {{ colors.input }};
      --list-bg: {{ colors.list_bg }};
      --selected-bg: {{ colors.selected_bg }};
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: Segoe UI, Arial, sans-serif;
    }
    .app {
      display: grid;
      grid-template-columns: 420px 1fr;
      min-height: 100vh;
    }
    .sidebar {
      background: var(--sidebar);
      border-right: 1px solid var(--border);
      padding: 18px 14px;
      overflow-y: auto;
    }
    .main {
      padding: 24px;
    }
    h1, h2, h3, p { margin: 0; }
    .top-title {
      font-size: 2rem;
      font-weight: 700;
      margin-bottom: 6px;
    }
    .subtle {
      color: var(--muted);
      font-size: 0.95rem;
    }
    .button-row {
      display: flex;
      gap: 10px;
      margin: 18px 0;
      flex-wrap: wrap;
    }
    .btn, .btn-inline {
      background: var(--button);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      text-decoration: none;
      padding: 11px 14px;
      font-weight: 600;
      cursor: pointer;
      display: inline-block;
    }
    .btn:hover, .btn-inline:hover { background: var(--button-hover); }
    .section-label {
      color: var(--muted);
      font-weight: 700;
      margin: 20px 6px 8px;
      text-transform: uppercase;
      font-size: 0.8rem;
      letter-spacing: 0.05em;
    }
    .account-card {
      display: block;
      text-decoration: none;
      color: inherit;
      background: var(--list-bg);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px;
      margin-bottom: 10px;
    }
    .account-card.selected {
      background: var(--selected-bg);
      border-color: var(--accent);
    }
    .account-card:hover {
      border-color: var(--accent);
    }
    .account-row-top {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: flex-start;
    }
    .account-name { font-weight: 700; font-size: 1rem; }
    .account-meta {
      color: var(--muted);
      font-size: 0.84rem;
      margin-top: 7px;
    }
    .account-balance {
      font-weight: 700;
      margin-top: 10px;
      font-size: 1.05rem;
    }
    .pct-positive { color: var(--green); font-weight: 700; }
    .pct-negative { color: var(--red); font-weight: 700; }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(260px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }
    .panel {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 22px;
    }
    .panel-title {
      color: var(--muted);
      font-weight: 700;
      font-size: 0.82rem;
      text-transform: uppercase;
      margin-bottom: 12px;
      letter-spacing: 0.05em;
    }
    .big-number {
      font-size: 2rem;
      font-weight: 800;
    }
    .details {
      line-height: 1.7;
      color: var(--muted);
      white-space: pre-line;
    }
    .wide {
      grid-column: 1 / -1;
    }
    form {
      display: grid;
      gap: 14px;
    }
    label {
      display: grid;
      gap: 6px;
      font-weight: 600;
      color: var(--muted);
    }
    input, select {
      width: 100%;
      padding: 12px 13px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--input);
      color: var(--text);
      font-size: 1rem;
    }
    .flash {
      background: #16331f;
      border: 1px solid #255934;
      color: #b6f7c6;
      padding: 12px 14px;
      border-radius: 12px;
      margin-bottom: 14px;
    }
    .flash.error {
      background: #331616;
      border-color: #5a2525;
      color: #ffb8b8;
    }
    .actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .danger {
      background: #3a1717;
      border-color: #6a2525;
    }
    .danger:hover {
      background: #4a1b1b;
    }
    @media (max-width: 980px) {
      .app { grid-template-columns: 1fr; }
      .sidebar { border-right: none; border-bottom: 1px solid var(--border); max-height: 45vh; }
      .grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      <div class="top-title">Accounts</div>
      <p class="subtle">Free web version</p>

      <div class="button-row">
        <a class="btn" href="{{ url_for('add_account') }}">Add Account</a>
        {% if selected_account %}
          <a class="btn" href="{{ url_for('edit_account', account_id=selected_account['id']) }}">Edit Account</a>
        {% endif %}
      </div>

      <div class="section-label">Evaluation</div>
      {% for account in evaluation_accounts %}
        <a class="account-card {% if selected_account and selected_account['id'] == account['id'] %}selected{% endif %}" href="{{ url_for('index', selected=account['id']) }}">
          <div class="account-row-top">
            <div>
              <div class="account-name">{{ account['name'] }}</div>
              <div class="account-meta">{{ account['phase'] }} • {{ account['account_type'] }}</div>
            </div>
            <div class="{% if account['percent_change'] >= 0 %}pct-positive{% else %}pct-negative{% endif %}">
              {{ '%+.2f'|format(account['percent_change']) }}%
            </div>
          </div>
          <div class="account-balance">${{ '{:,.2f}'.format(account['balance']) }}</div>
        </a>
      {% endfor %}

      <div class="section-label">Live</div>
      {% for account in live_accounts %}
        <a class="account-card {% if selected_account and selected_account['id'] == account['id'] %}selected{% endif %}" href="{{ url_for('index', selected=account['id']) }}">
          <div class="account-row-top">
            <div>
              <div class="account-name">{{ account['name'] }}</div>
              <div class="account-meta">{{ account['phase'] }} • {{ account['account_type'] }}</div>
            </div>
            <div class="{% if account['percent_change'] >= 0 %}pct-positive{% else %}pct-negative{% endif %}">
              {{ '%+.2f'|format(account['percent_change']) }}%
            </div>
          </div>
          <div class="account-balance">${{ '{:,.2f}'.format(account['balance']) }}</div>
        </a>
      {% endfor %}
    </aside>

    <main class="main">
      {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
          {% for category, message in messages %}
            <div class="flash {% if category == 'error' %}error{% endif %}">{{ message }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      {% if page == 'dashboard' and selected_account %}
        <div class="top-title">Trading Dashboard</div>
        <div class="grid">
          <div class="panel">
            <div class="panel-title">Balance</div>
            <div class="big-number">${{ '{:,.2f}'.format(selected_account['balance']) }}</div>
            <div class="{% if selected_account['percent_change'] >= 0 %}pct-positive{% else %}pct-negative{% endif %}" style="margin-top:12px; font-weight:700;">
              {% if selected_account['percent_change'] >= 0 %}
                Up {{ '%.2f'|format(selected_account['percent_change']) }}%
              {% else %}
                Down {{ '%.2f'|format(selected_account['percent_change']|abs) }}%
              {% endif %}
            </div>
          </div>
          <div class="panel">
            <div class="panel-title">Phase / Stage</div>
            <div class="big-number">{{ selected_account['phase'] }}</div>
            <div class="subtle" style="margin-top:12px;">{{ selected_account['firm'] }}</div>
          </div>
          <div class="panel wide">
            <div class="panel-title">Account Details</div>
            <div class="details">Account Name: {{ selected_account['name'] }}
Firm: {{ selected_account['firm'] }}
Account Type: {{ selected_account['account_type'] }}
Phase / Stage: {{ selected_account['phase'] }}
Starting Balance: ${{ '{:,.2f}'.format(selected_account['starting_balance']) }}
Current Balance: ${{ '{:,.2f}'.format(selected_account['balance']) }}
Max Drawdown Balance: ${{ '{:,.2f}'.format(selected_account['max_drawdown_balance']) }}
{% if selected_account['account_type'] != 'Live' %}Profit Target: ${{ '{:,.2f}'.format(selected_account['profit_target']) }}{% else %}Profit Target: N/A for Live account{% endif %}</div>
            <div style="margin-top:18px;">
              <a class="btn-inline" href="{{ url_for('edit_account', account_id=selected_account['id']) }}">Edit This Account</a>
            </div>
          </div>
          <div class="panel wide">
            <div class="panel-title">Quick Update Balance</div>
            <form method="post" action="{{ url_for('quick_update_balance', account_id=selected_account['id']) }}">
              <label>
                New Balance
                <input name="balance" value="{{ '{:,.2f}'.format(selected_account['balance']) }}" required>
              </label>
              <div class="actions">
                <button class="btn-inline" type="submit">Update</button>
              </div>
            </form>
          </div>
        </div>
      {% elif page in ['add', 'edit'] %}
        <div class="top-title">{{ 'Add Account' if page == 'add' else 'Edit Account' }}</div>
        <div class="grid">
          <div class="panel wide">
            <form method="post">
              <label>
                Firm
                <select name="firm_selector" id="firm_selector" onchange="toggleCustomFirm()">
                  {% for firm in firm_options %}
                    <option value="{{ firm }}" {% if form_values.firm_selector == firm %}selected{% endif %}>{{ firm }}</option>
                  {% endfor %}
                </select>
              </label>

              <label id="custom_firm_wrap" style="display:{% if form_values.firm_selector == 'Custom...' %}grid{% else %}none{% endif %};">
                Custom Firm Name
                <input name="custom_firm" id="custom_firm" value="{{ form_values.custom_firm }}">
              </label>

              <label>
                Account Type
                <select name="account_type" id="account_type" onchange="toggleProfitTarget()">
                  {% for item in account_type_options %}
                    <option value="{{ item }}" {% if form_values.account_type == item %}selected{% endif %}>{{ item }}</option>
                  {% endfor %}
                </select>
              </label>

              <label>
                Phase / Stage
                <select name="phase" id="phase" onchange="updateAutoName()">
                  {% for phase in phase_options %}
                    <option value="{{ phase }}" {% if form_values.phase == phase %}selected{% endif %}>{{ phase }}</option>
                  {% endfor %}
                </select>
              </label>

              <label>
                Starting Balance
                <input name="starting_balance" id="starting_balance" value="{{ form_values.starting_balance }}" oninput="updateAutoName()" required>
              </label>

              <label>
                Account Name (auto)
                <input name="account_name" id="account_name" value="{{ form_values.account_name }}" readonly>
              </label>

              <label>
                Current Balance
                <input name="balance" value="{{ form_values.balance }}" required>
              </label>

              <label>
                Max Drawdown Balance
                <input name="max_drawdown_balance" value="{{ form_values.max_drawdown_balance }}" required>
              </label>

              <label id="profit_target_wrap">
                Profit Target
                <input name="profit_target" id="profit_target" value="{{ form_values.profit_target }}" {% if form_values.account_type == 'Live' %}disabled{% endif %}>
              </label>

              <div class="actions">
                <button class="btn-inline" type="submit">Save</button>
                <a class="btn-inline" href="{{ url_for('index', selected=selected_id) }}">Cancel</a>
                {% if page == 'edit' %}
                  <button class="btn-inline danger" type="submit" formaction="{{ url_for('delete_account', account_id=form_values.id) }}" formmethod="post">Delete</button>
                {% endif %}
              </div>
            </form>
          </div>
        </div>
      {% else %}
        <div class="top-title">No accounts found</div>
      {% endif %}
    </main>
  </div>

  <script>
    function getFirmName() {
      const selector = document.getElementById('firm_selector');
      const custom = document.getElementById('custom_firm');
      if (!selector) return '';
      return selector.value === 'Custom...' ? (custom ? custom.value : '') : selector.value;
    }

    function updateAutoName() {
      const firm = getFirmName();
      const phase = document.getElementById('phase');
      const start = document.getElementById('starting_balance');
      const accountName = document.getElementById('account_name');
      if (!phase || !start || !accountName) return;
      const phaseValue = phase.value || '';
      const startValue = start.value || '';
      if (firm && phaseValue && startValue) {
        accountName.value = `${firm} - ${phaseValue} - ${startValue}`;
      } else if (firm && phaseValue) {
        accountName.value = `${firm} - ${phaseValue}`;
      } else {
        accountName.value = '';
      }
    }

    function toggleCustomFirm() {
      const selector = document.getElementById('firm_selector');
      const wrap = document.getElementById('custom_firm_wrap');
      if (!selector || !wrap) return;
      wrap.style.display = selector.value === 'Custom...' ? 'grid' : 'none';
      updateAutoName();
    }

    function toggleProfitTarget() {
      const type = document.getElementById('account_type');
      const target = document.getElementById('profit_target');
      if (!type || !target) return;
      if (type.value === 'Live') {
        target.value = '0';
        target.disabled = true;
      } else {
        target.disabled = false;
      }
    }

    document.addEventListener('DOMContentLoaded', function () {
      const custom = document.getElementById('custom_firm');
      if (custom) {
        custom.addEventListener('input', updateAutoName);
      }
      toggleCustomFirm();
      toggleProfitTarget();
      updateAutoName();
    });
  </script>
</body>
</html>
"""


def build_form_values(account: sqlite3.Row | None = None) -> dict[str, Any]:
    if account is None:
        return {
            "id": None,
            "firm_selector": FIRM_OPTIONS[0],
            "custom_firm": "",
            "account_type": "Evaluation",
            "phase": PHASE_OPTIONS[0],
            "starting_balance": "",
            "balance": "",
            "max_drawdown_balance": "",
            "profit_target": "",
            "account_name": "",
        }

    firm = account["firm"]
    known = firm in FIRM_OPTIONS
    return {
        "id": account["id"],
        "firm_selector": firm if known else "Custom...",
        "custom_firm": "" if known else firm,
        "account_type": account["account_type"],
        "phase": account["phase"],
        "starting_balance": format_whole_number(account["starting_balance"]),
        "balance": format_whole_number(account["balance"]),
        "max_drawdown_balance": format_whole_number(account["max_drawdown_balance"]),
        "profit_target": format_whole_number(account["profit_target"]),
        "account_name": account["name"],
    }


def add_percent_changes(accounts: list[sqlite3.Row]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for account in accounts:
        item = dict(account)
        item["percent_change"] = calculate_percent_change(account)
        output.append(item)
    return output


def render_dashboard(page: str = "dashboard", selected_id: int | None = None, form_values: dict[str, Any] | None = None) -> str:
    accounts = fetch_accounts()
    accounts_with_pct = add_percent_changes(accounts)
    evaluation_accounts = [a for a in accounts_with_pct if a["account_type"] != "Live"]
    live_accounts = [a for a in accounts_with_pct if a["account_type"] == "Live"]

    if selected_id is None and accounts_with_pct:
        selected_account = accounts_with_pct[0]
        selected_id = selected_account["id"]
    else:
        selected_account = next((a for a in accounts_with_pct if a["id"] == selected_id), None)

    return render_template_string(
        TEMPLATE,
        colors=COLORS,
        page=page,
        evaluation_accounts=evaluation_accounts,
        live_accounts=live_accounts,
        selected_account=selected_account,
        selected_id=selected_id,
        form_values=form_values,
        firm_options=FIRM_OPTIONS + ["Custom..."],
        account_type_options=ACCOUNT_TYPE_OPTIONS,
        phase_options=PHASE_OPTIONS,
    )


@app.route("/")
def index() -> str:
    selected = request.args.get("selected", type=int)
    return render_dashboard(selected_id=selected)


@app.route("/quick-update/<int:account_id>", methods=["POST"])
def quick_update_balance(account_id: int):
    account = fetch_account(account_id)
    if account is None:
        flash("Account not found.", "error")
        return redirect(url_for("index"))

    try:
        new_balance = parse_money(request.form["balance"])
    except (KeyError, ValueError):
        flash("Please enter a valid balance.", "error")
        return redirect(url_for("index", selected=account_id))

    db = get_db()
    db.execute("UPDATE accounts SET balance = ? WHERE id = ?", (new_balance, account_id))
    db.commit()
    flash("Balance updated.", "success")
    return redirect(url_for("index", selected=account_id))


@app.route("/add", methods=["GET", "POST"])
def add_account():
    form_values = build_form_values()

    if request.method == "POST":
        try:
            firm_selector = request.form["firm_selector"].strip()
            custom_firm = request.form.get("custom_firm", "").strip()
            firm = custom_firm if firm_selector == "Custom..." else firm_selector
            account_type = request.form["account_type"].strip()
            phase = request.form["phase"].strip()
            starting_balance = parse_money(request.form["starting_balance"])
            balance = parse_money(request.form["balance"])
            max_drawdown_balance = parse_money(request.form["max_drawdown_balance"])
            profit_target = 0.0 if account_type == "Live" else parse_money(request.form["profit_target"])

            if not firm:
                raise ValueError("Please choose or enter a firm.")

            name = auto_generate_account_name(firm, phase, starting_balance)
            db = get_db()
            cursor = db.execute(
                """
                INSERT INTO accounts (
                    name, firm, phase, account_type,
                    starting_balance, balance, max_drawdown_balance, profit_target
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, firm, phase, account_type, starting_balance, balance, max_drawdown_balance, profit_target),
            )
            db.commit()
            flash("Account added.", "success")
            return redirect(url_for("index", selected=cursor.lastrowid))
        except ValueError as exc:
            flash(str(exc), "error")
            form_values = {
                "id": None,
                "firm_selector": request.form.get("firm_selector", FIRM_OPTIONS[0]),
                "custom_firm": request.form.get("custom_firm", ""),
                "account_type": request.form.get("account_type", "Evaluation"),
                "phase": request.form.get("phase", PHASE_OPTIONS[0]),
                "starting_balance": request.form.get("starting_balance", ""),
                "balance": request.form.get("balance", ""),
                "max_drawdown_balance": request.form.get("max_drawdown_balance", ""),
                "profit_target": request.form.get("profit_target", ""),
                "account_name": request.form.get("account_name", ""),
            }

    return render_dashboard(page="add", form_values=form_values)


@app.route("/edit/<int:account_id>", methods=["GET", "POST"])
def edit_account(account_id: int):
    account = fetch_account(account_id)
    if account is None:
        flash("Account not found.", "error")
        return redirect(url_for("index"))

    form_values = build_form_values(account)

    if request.method == "POST":
        try:
            firm_selector = request.form["firm_selector"].strip()
            custom_firm = request.form.get("custom_firm", "").strip()
            firm = custom_firm if firm_selector == "Custom..." else firm_selector
            account_type = request.form["account_type"].strip()
            phase = request.form["phase"].strip()
            starting_balance = parse_money(request.form["starting_balance"])
            balance = parse_money(request.form["balance"])
            max_drawdown_balance = parse_money(request.form["max_drawdown_balance"])
            profit_target = 0.0 if account_type == "Live" else parse_money(request.form["profit_target"])

            if not firm:
                raise ValueError("Please choose or enter a firm.")

            name = auto_generate_account_name(firm, phase, starting_balance)
            db = get_db()
            db.execute(
                """
                UPDATE accounts
                SET name = ?, firm = ?, phase = ?, account_type = ?,
                    starting_balance = ?, balance = ?, max_drawdown_balance = ?, profit_target = ?
                WHERE id = ?
                """,
                (name, firm, phase, account_type, starting_balance, balance, max_drawdown_balance, profit_target, account_id),
            )
            db.commit()
            flash("Account updated.", "success")
            return redirect(url_for("index", selected=account_id))
        except ValueError as exc:
            flash(str(exc), "error")
            form_values = {
                "id": account_id,
                "firm_selector": request.form.get("firm_selector", FIRM_OPTIONS[0]),
                "custom_firm": request.form.get("custom_firm", ""),
                "account_type": request.form.get("account_type", "Evaluation"),
                "phase": request.form.get("phase", PHASE_OPTIONS[0]),
                "starting_balance": request.form.get("starting_balance", ""),
                "balance": request.form.get("balance", ""),
                "max_drawdown_balance": request.form.get("max_drawdown_balance", ""),
                "profit_target": request.form.get("profit_target", ""),
                "account_name": request.form.get("account_name", ""),
            }

    return render_dashboard(page="edit", selected_id=account_id, form_values=form_values)


@app.route("/delete/<int:account_id>", methods=["POST"])
def delete_account(account_id: int):
    db = get_db()
    db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    db.commit()
    flash("Account deleted.", "success")
    return redirect(url_for("index"))


import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
