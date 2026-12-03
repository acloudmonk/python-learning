import argparse

from queue_simulation.simulation import customer_waits, generate_workload, summarize_waits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare wait times in a simulated queue.")
    parser.add_argument(
        "--customers", type=int, default=1000, help="number of arrivals (default: 1000)"
    )
    parser.add_argument(
        "--staff", type=int, nargs="+", default=[1, 2, 3], help="staffing levels (default: 1 2 3)"
    )
    parser.add_argument(
        "--mean-interarrival", type=float, default=2.0, help="mean gap in minutes (default: 2)"
    )
    parser.add_argument(
        "--mean-service", type=float, default=4.0, help="mean service in minutes (default: 4)"
    )
    parser.add_argument("--seed", type=int, default=42, help="random seed (default: 42)")
    args = parser.parse_args(argv)

    staffing = sorted(set(args.staff))
    if staffing[0] < 1:
        parser.error("Staffing levels must be at least 1.")

    try:
        customers = generate_workload(
            args.customers,
            mean_interarrival=args.mean_interarrival,
            mean_service=args.mean_service,
            seed=args.seed,
        )
        results = [
            (servers, summarize_waits(customer_waits(customers, servers)))
            for servers in staffing
        ]
    except ValueError as error:
        parser.error(str(error))
    except OverflowError:
        parser.error("Wait metrics exceed the supported numeric range.")

    print(f"Customers: {args.customers} | Seed: {args.seed} | Time unit: minutes")
    print(f"{'Staff':>5}  {'Mean wait':>10}  {'P95 wait':>10}  {'Max wait':>10}  {'Waited':>7}")
    for servers, summary in results:
        waited = summary.waited / args.customers
        print(
            f"{servers:>5}  {summary.mean:>10.2f}  {summary.p95:>10.2f}  "
            f"{summary.maximum:>10.2f}  {waited:>7.1%}"
        )
    return 0
