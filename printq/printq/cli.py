"""printq command line."""
import argparse
import getpass
import os
import sys

from . import store


def _fmt_jobs(jobs) -> str:
    rows = [f"{'id':8}  {'name':28} {'left':>4}/{'qty':<4} {'colour':8} {'due':10}  process"]
    for j in jobs:
        rows.append(
            f"{j.id:8}  {j.name[:28]:28} {j.remaining:>4}/{j.qty:<4} {j.color:8} "
            f"{(j.due or '-'):10}  {os.path.basename(j.process)}"
        )
    return "\n".join(rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="printq", description="K2 SE print queue")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="queue an STL (already oriented for printing)")
    a.add_argument("stl")
    a.add_argument("--qty", type=int, default=1)
    a.add_argument("--color", default="white")
    a.add_argument("--process", help="Orca process JSON (default: profiles/base-process.json)")
    a.add_argument("--due", help="YYYY-MM-DD; earlier due prints first")
    a.add_argument("--note", default="")
    a.add_argument("--by", default=os.environ.get("PRINTQ_BY", getpass.getuser()))

    ls = sub.add_parser("list", help="show queued jobs")
    ls.add_argument("--all", action="store_true", help="include finished jobs")

    r = sub.add_parser("rm", help="remove a job")
    r.add_argument("id")

    d = sub.add_parser("done", help="mark parts printed")
    d.add_argument("id", nargs="?")
    d.add_argument("--count", type=int, default=1)

    s = sub.add_parser("spool", help="set grams left on a spool")
    s.add_argument("color")
    s.add_argument("grams", type=float)
    return p


def run(args) -> None:
    if args.cmd == "add":
        j = store.add_job(args.stl, args.qty, args.color, args.process, args.due, args.note, args.by)
        print(f"queued {j.id}  {j.name} x{j.qty} ({j.color})")
    elif args.cmd == "list":
        print(_fmt_jobs(store.list_jobs(include_done=args.all)))
    elif args.cmd == "rm":
        store.remove_job(args.id)
        print(f"removed {args.id}")
    elif args.cmd == "done":
        j = store.mark_done(args.id, args.count)
        print(f"{j.id} {j.name}: {j.remaining} left")
    elif args.cmd == "spool":
        store.set_spool(args.color, args.grams)
        print(f"{args.color}: {args.grams:.0f} g")


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except (ValueError, KeyError, FileNotFoundError) as e:
        msg = e.args[0] if e.args else str(e)
        print(f"printq: {msg}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
