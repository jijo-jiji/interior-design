"""Manage visualizer companies and logins (run on the server).

    python backend/visualize_admin.py add-company kayu "Kayu Kabinet Sdn Bhd" --quota 200
    python backend/visualize_admin.py add-user kayu ali@kayu.my --name "Ali" [--admin]
    python backend/visualize_admin.py password ali@kayu.my
    python backend/visualize_admin.py disable ali@kayu.my      (or enable)
    python backend/visualize_admin.py quota kayu 300             (0 = no limit)
    python backend/visualize_admin.py list

Passwords are typed at a hidden prompt and stored only as scrypt hashes.
"""
from __future__ import annotations

import argparse
import getpass
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import visualize_auth as A  # noqa: E402


def ask_password() -> str:
    while True:
        pw = getpass.getpass("New password (at least 10 characters): ")
        if len(pw) < 10:
            print("Too short.")
        elif pw != getpass.getpass("Type it again: "):
            print("They don't match.")
        else:
            return pw


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("add-company"); c.add_argument("id"); c.add_argument("name"); c.add_argument("--quota", type=int, default=0)
    u = sub.add_parser("add-user"); u.add_argument("company"); u.add_argument("email"); u.add_argument("--name", default="")
    u.add_argument("--admin", action="store_true")
    p = sub.add_parser("password"); p.add_argument("email")
    for name in ("disable", "enable"):
        sub.add_parser(name).add_argument("email")
    q = sub.add_parser("quota"); q.add_argument("company"); q.add_argument("pictures", type=int)
    e = sub.add_parser("engine", help="picture engine for the company's salespeople")
    e.add_argument("company"); e.add_argument("engine", choices=A.ENGINES)
    sub.add_parser("list")
    args = ap.parse_args()

    data = A.load()
    if args.cmd == "add-company":
        if not re.fullmatch(r"[a-z0-9-]{2,30}", args.id) or args.id == A.LOCAL_COMPANY:
            sys.exit("Company id: 2-30 lowercase letters, digits or '-' (not 'local').")
        if args.id in data["companies"]:
            sys.exit("That company already exists.")
        data["companies"][args.id] = {"name": args.name, "quota": args.quota or None, "usage": {}, "created": A._now()}
    elif args.cmd == "add-user":
        email = args.email.strip().lower()
        if args.company not in data["companies"]:
            sys.exit("No such company; add it first.")
        if email in data["users"]:
            sys.exit("That email already has a login.")
        data["users"][email] = {"company": args.company, "name": args.name, "role": "admin" if args.admin else "sales",
                                "password": A.hash_password(ask_password()), "created": A._now()}
    elif args.cmd == "password":
        user = data["users"].get(args.email.lower()) or sys.exit("No such user.")
        user["password"] = A.hash_password(ask_password())  # also logs them out everywhere
    elif args.cmd in ("disable", "enable"):
        user = data["users"].get(args.email.lower()) or sys.exit("No such user.")
        user["disabled"] = args.cmd == "disable"
    elif args.cmd == "quota":
        comp = data["companies"].get(args.company) or sys.exit("No such company.")
        comp["quota"] = args.pictures or None
    elif args.cmd == "engine":
        comp = data["companies"].get(args.company) or sys.exit("No such company.")
        comp["sales_engine"] = args.engine
    else:
        for cid, comp in data["companies"].items():
            used = (comp.get("usage") or {}).get(A.month(), 0)
            print(f"{cid}: {comp['name']}  |  {used}/{comp.get('quota') or 'no limit'} pictures this month"
                  f"  |  salespeople use {comp.get('sales_engine') or A.DEFAULT_SALES_ENGINE}")
            for email, user in data["users"].items():
                if user["company"] == cid:
                    print(f"    {email}  {user.get('name', '')}  {user.get('role')}{'  (disabled)' if user.get('disabled') else ''}")
        return
    A.save(data)
    print("Saved.")


if __name__ == "__main__":
    main()
