"""Verify SimulationRunner can write and execute a trivial script without Brian2 dependency."""
from src.services.simulation_runner import SimulationRunner, get_simulation_runner


def run():
    runner = get_simulation_runner()
    print("SimulationRunner instance:", isinstance(runner, SimulationRunner))

    code = "print('hello_sim')\n"
    res = runner.run(code, filename="dev_test_sim.py")
    print("run success:", res.get("success"))
    if not res.get("success"):
        print("error:", res.get("error"))
    else:
        print("stdout:", res.get("stdout"))


if __name__ == "__main__":
    run()
