from collections.abc import Sequence
from dataclasses import dataclass
from heapq import heapreplace
from math import isfinite
from random import Random
from statistics import fmean


@dataclass(frozen=True)
class Customer:
    arrival: float
    service: float


@dataclass(frozen=True)
class WaitSummary:
    mean: float
    p95: float
    maximum: float
    waited: int


def generate_workload(
    count: int, *, mean_interarrival: float, mean_service: float, seed: int
) -> tuple[Customer, ...]:
    """Sample one sequence of arrival and service times, in minutes."""
    if count < 1:
        raise ValueError("Customers must be at least 1.")
    if not isfinite(mean_interarrival) or mean_interarrival <= 0:
        raise ValueError("Mean interarrival time must be finite and positive.")
    if not isfinite(mean_service) or mean_service <= 0:
        raise ValueError("Mean service time must be finite and positive.")

    rng = Random(seed)
    arrival = 0.0
    customers = []
    for _ in range(count):
        arrival += rng.expovariate(1.0) * mean_interarrival
        service = rng.expovariate(1.0) * mean_service
        if not isfinite(arrival) or not isfinite(service):
            raise ValueError("Sampled times exceed the supported numeric range.")
        customers.append(Customer(arrival, service))
    return tuple(customers)


def customer_waits(customers: Sequence[Customer], servers: int) -> list[float]:
    """Return waits in arrival order for one first-come, first-served queue."""
    if servers < 1:
        raise ValueError("Staffing levels must be at least 1.")
    if not customers:
        return []

    # All servers are available at time zero. Extra servers beyond the
    # customer count could never be used, so omit them from the heap.
    available = [0.0] * min(servers, len(customers))
    previous_arrival = 0.0
    waits = []
    for customer in customers:
        if not isfinite(customer.arrival) or customer.arrival < previous_arrival:
            raise ValueError("Arrivals must be finite, nonnegative, and in order.")
        if not isfinite(customer.service) or customer.service < 0:
            raise ValueError("Service times must be finite and nonnegative.")

        start = max(customer.arrival, available[0])
        finish = start + customer.service
        if not isfinite(finish):
            raise ValueError("Service finish time exceeds the supported numeric range.")

        heapreplace(available, finish)
        waits.append(start - customer.arrival)
        previous_arrival = customer.arrival
    return waits


def summarize_waits(waits: Sequence[float]) -> WaitSummary:
    """Calculate wait metrics using the nearest-rank 95th percentile."""
    if not waits:
        raise ValueError("At least one wait is needed for a summary.")

    ranked = sorted(waits)
    rank = (95 * len(ranked) + 99) // 100
    return WaitSummary(
        mean=fmean(ranked),
        p95=ranked[rank - 1],
        maximum=ranked[-1],
        waited=sum(wait > 0 for wait in ranked),
    )
