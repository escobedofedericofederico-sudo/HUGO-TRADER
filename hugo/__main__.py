"""Command line interface: python -m hugo {pulse|talk|autonomy}."""
import argparse
import json
from .local_llm import ask, device_snapshot, server_status


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m hugo", description="HUGO local para Termux")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pulse", help="Estado del servidor y del dispositivo")
    talk = sub.add_parser("talk", help="Consulta al modelo local")
    talk.add_argument("query", nargs="+", help="Texto de la consulta")
    talk.add_argument("--attempts", type=int, default=3, choices=(1, 2, 3))
    autonomy = sub.add_parser("autonomy", help="Elegir y registrar el siguiente paso autónomo seguro")
    autonomy.add_argument("--goal", default=None, help="Objetivo de HUGO")
    autonomy.add_argument("--state-dir", default="state")
    args = parser.parse_args()
    if args.command == "pulse":
        print(json.dumps({"llm": server_status(), "device": device_snapshot()}, ensure_ascii=False, indent=2))
    elif args.command == "autonomy":
        from .autonomy import DEFAULT_GOAL, run_cycle
        try:
            result = run_cycle(args.goal or DEFAULT_GOAL, args.state_dir)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except (OSError, RuntimeError, ValueError) as exc:
            raise SystemExit(str(exc))
    else:
        try:
            print(ask(" ".join(args.query), attempts=args.attempts))
        except (RuntimeError, ValueError) as exc:
            raise SystemExit(str(exc))


if __name__ == "__main__":
    main()
