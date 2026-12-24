"""Command line interface: python -m hugo {pulse|talk|autonomy|autonomy-loop}."""
import argparse
import json
from .local_llm import ask, device_snapshot, server_status


def _print_cycle(result: dict) -> None:
    print(json.dumps(result, ensure_ascii=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m hugo", description="HUGO local para Termux")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pulse", help="Estado del servidor y del dispositivo")
    talk = sub.add_parser("talk", help="Consulta al modelo local")
    talk.add_argument("query", nargs="+", help="Texto de la consulta")
    talk.add_argument("--attempts", type=int, default=3, choices=(1, 2, 3))
    autonomy = sub.add_parser("autonomy", help="Elegir y registrar un paso autónomo")
    autonomy.add_argument("--goal", default=None, help="Objetivo de HUGO")
    autonomy.add_argument("--state-dir", default="state")
    loop = sub.add_parser("autonomy-loop", help="Repetir el pensamiento local hasta Ctrl+C")
    loop.add_argument("--goal", default=None, help="Objetivo de HUGO")
    loop.add_argument("--state-dir", default="state")
    loop.add_argument("--interval", type=int, default=300, help="Pausa entre ciclos en segundos (mínimo 60)")
    loop.add_argument("--cycles", type=int, default=0, help="Cantidad máxima; 0 significa continuo hasta Ctrl+C")
    args = parser.parse_args()
    if args.command == "pulse":
        print(json.dumps({"llm": server_status(), "device": device_snapshot()}, ensure_ascii=False, indent=2))
    elif args.command in ("autonomy", "autonomy-loop"):
        from .autonomy import DEFAULT_GOAL, run_cycle, run_loop
        goal = args.goal or DEFAULT_GOAL
        try:
            if args.command == "autonomy":
                _print_cycle(run_cycle(goal, args.state_dir))
            else:
                print("HUGO inició su ciclo local. Ctrl+C lo detiene; tres fallos seguidos del modelo lo paran.", flush=True)
                count = run_loop(goal, args.state_dir, args.interval, args.cycles,
                                 emit_fn=_print_cycle)
                print(f"Ciclo detenido. Decisiones registradas: {count}", flush=True)
        except KeyboardInterrupt:
            print("\nHUGO detenido por el usuario. El historial quedó guardado.", flush=True)
        except (OSError, RuntimeError, ValueError) as exc:
            raise SystemExit(str(exc))
    else:
        try:
            print(ask(" ".join(args.query), attempts=args.attempts))
        except (RuntimeError, ValueError) as exc:
            raise SystemExit(str(exc))


if __name__ == "__main__":
    main()
