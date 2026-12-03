# Queue simulation

Compare how long customers wait when the same line has different numbers of servers. The command generates a workload from a seed and replays it at every staffing level.

## Install and run

From the repository root in PowerShell:

```powershell
cd projects/queue_simulation
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\queue-sim --customers 1000 --staff 1 2 3 --mean-interarrival 2 --mean-service 4 --seed 42
```

The table reports mean wait, 95th-percentile wait, and longest wait in minutes. Wait is measured from arrival until service starts. The 95th percentile is the wait at rank `ceil(0.95 × number of customers)` after sorting from shortest to longest. The last column shows the percentage who had to wait.

## How the model works

The simulation starts with an empty line and identical available servers. Arrival gaps and service times are independent exponential draws with the supplied means. Customers are served first come, first served. Each customer starts at the later of their arrival and the earliest server availability. A min-heap tracks when each server is next available.

The run ends after the specified number of customers, who all receive service. The table describes a finite run from an empty queue. Repeat with several seeds to see how results vary between workloads. Within a run, every staffing level sees the same customers in the same order. Repeating the command with the same inputs and Python version reproduces the workload.

## Practice and references

- Predict the waits by hand for customers arriving at minutes 0, 1, and 2 with service times of 4, 3, and 2 minutes. Check your result against the tests for one and two servers.
- Compare staffing levels 2, 3, and 4 with the command above, then repeat with a mean service time of 6 minutes. Check whether the mean wait and the 95th percentile respond in the same way.
- Study the queue discipline and the sampling and heap operations. [MIT lecture handout](https://ocw.mit.edu/courses/6-00sc-introduction-to-computer-science-and-programming-spring-2011/resources/mit6_00scs11_lec25/) · [MIT OpenCourseWare video](https://www.youtube.com/watch?v=aqd0sR5rygk) · [Python `random`](https://docs.python.org/3/library/random.html) · [Python `heapq`](https://docs.python.org/3/library/heapq.html)

Run the tests in the project directory:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```
