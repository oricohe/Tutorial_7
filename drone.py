"""SkyDrop delivery planner: can our drone make this delivery?

One drone, one delivery, out and back:

  1. It flies OUT to the customer, carrying the parcel (the payload).
  2. It drops the parcel and flies BACK empty.
  3. It must land with at least 20% of its battery left (the reserve).

The rules are in docs/spec.md. Each rule there has an ID (SC1, SC2, ...),
and the code below says which rule it implements.
"""
import argparse
import sys
from dataclasses import dataclass

BATTERY_WH = 500.0        # a full battery, in watt-hours
RESERVE_FRACTION = 0.20   # SC2: land with at least 20% of the battery
AIRSPEED_MS = 15.0        # cruise speed through the air, in m/s
BASE_POWER_W = 400.0      # power draw with no payload, in watts
POWER_PER_KG_W = 80.0     # extra power for each kg of payload, in watts
MAX_PAYLOAD_KG = 3.0      # SC3: the heaviest parcel we may carry


@dataclass
class Plan:
    distance_km: float
    payload_kg: float
    headwind_ms: float
    energy_out_wh: float
    energy_back_wh: float
    battery_left_wh: float
    feasible: bool

    @property
    def energy_used_wh(self):
        return self.energy_out_wh + self.energy_back_wh


def power_w(payload_kg):
    """How much power the drone uses while it flies, in watts.

    An empty drone uses 400 W. Each kg of parcel adds 80 W,
    so a heavier parcel uses more power.

    Rule: SC1 (energy of a round trip).
    """
    return BASE_POWER_W + POWER_PER_KG_W * payload_kg


def leg_energy_wh(distance_km, payload_kg, wind_against_ms):
    """How much battery one flight in one direction uses, in watt-hours.

    Energy = power x time. A headwind slows the drone, so the flight takes
    longer and uses more energy. A tailwind does the opposite.
    wind_against_ms > 0 is a headwind, < 0 is a tailwind.

    Rules: SC1 (energy), SC4 (wind).
    """
    ground_speed_ms = AIRSPEED_MS - wind_against_ms
    if ground_speed_ms <= 0:
        raise ValueError("the drone cannot fly against this wind")
    hours = distance_km * 1000 / ground_speed_ms / 3600
    return power_w(payload_kg) * hours


def check_inputs(distance_km, payload_kg, headwind_ms):
    """Check that the inputs are allowed. Stop with an error if they are not.

    The distance must be more than 0 km. The parcel must weigh from 0 to
    3 kg. The headwind must be from 0 up to (not including) 15 m/s.

    Rules: SC3 (payload limit), SC4 (wind limits).
    """
    if distance_km <= 0:
        raise ValueError("distance must be more than 0 km")
    if payload_kg < 0:
        raise ValueError("payload cannot be negative")
    if payload_kg > MAX_PAYLOAD_KG:
        raise ValueError(f"payload {payload_kg:g} kg is over the {MAX_PAYLOAD_KG:g} kg limit")
    if not 0 <= headwind_ms < AIRSPEED_MS:
        raise ValueError(f"headwind must be from 0 to below {AIRSPEED_MS:g} m/s")


def plan_delivery(distance_km, payload_kg, headwind_ms=0.0):
    """Answer the big question: can the drone do this delivery?

    It checks the inputs, works out the energy for the flight out (with the
    parcel) and the flight back (empty), and sees how much battery is left.
    The delivery is feasible only if the 100 Wh reserve is still there.
    Returns a Plan with all the numbers.

    Rules: SC1 (energy), SC2 (reserve), SC4 (wind).
    """
    check_inputs(distance_km, payload_kg, headwind_ms)
    # SC1 + SC4: out with the parcel, into the headwind.
    out = leg_energy_wh(distance_km, payload_kg, headwind_ms)
    # SC1 + SC4: back empty; the same wind is now a tailwind.
    back = leg_energy_wh(distance_km, 0.0, -headwind_ms)
    left = BATTERY_WH - out - back
    # SC2: feasible only if the reserve is still in the battery at landing.
    feasible = left >= RESERVE_FRACTION * BATTERY_WH
    return Plan(distance_km, payload_kg, headwind_ms, out, back, left, feasible)


def max_distance_km(payload_kg, headwind_ms=0.0):
    """How far can the drone go, at most, and still have a feasible delivery? In km.

    Rule: SC6 (the longest delivery).
    """
    check_inputs(1.0, payload_kg, headwind_ms)

    out_speed_ms = AIRSPEED_MS - headwind_ms
    back_speed_ms = AIRSPEED_MS + headwind_ms
    reserve_wh = RESERVE_FRACTION * BATTERY_WH
    usable_per_km_wh = (
        power_w(payload_kg) * 1000 / (out_speed_ms * 3600)
        + power_w(0.0) * 1000 / (back_speed_ms * 3600)
    )
    exact_km = (BATTERY_WH - reserve_wh) / usable_per_km_wh

    candidate = round(exact_km, 2)
    epsilon_wh = 1e-9

    while plan_delivery(candidate, payload_kg, headwind_ms).battery_left_wh + epsilon_wh >= reserve_wh:
        next_candidate = candidate + 0.01
        if plan_delivery(next_candidate, payload_kg, headwind_ms).battery_left_wh + epsilon_wh < reserve_wh:
            return round(candidate, 2)
        candidate = next_candidate

    while plan_delivery(candidate, payload_kg, headwind_ms).battery_left_wh + epsilon_wh < reserve_wh:
        candidate -= 0.01
    return round(candidate, 2)


def main(argv=None):
    """Run the program from the terminal.

    It reads --distance, --payload and --headwind, plans the delivery, and
    prints the result, one line for each number. The exit code tells the
    answer: 0 = feasible, 1 = not feasible, 2 = the input was refused.

    Rule: SC5 (the command line).
    """
    parser = argparse.ArgumentParser(description="Can the drone make this delivery?")
    parser.add_argument("--distance", type=float, required=True, help="one way, in km")
    parser.add_argument("--payload", type=float, required=True, help="parcel mass, in kg")
    parser.add_argument("--headwind", type=float, default=0.0, help="wind on the way out, in m/s")
    args = parser.parse_args(argv)
    try:
        plan = plan_delivery(args.distance, args.payload, args.headwind)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    print(f"distance: {plan.distance_km:.1f} km")
    print(f"payload: {plan.payload_kg:.1f} kg")
    print(f"headwind: {plan.headwind_ms:.1f} m/s")
    print(f"energy used: {plan.energy_used_wh:.1f} Wh")
    print(f"battery left: {plan.battery_left_wh:.1f} Wh")
    print(f"reserve: {RESERVE_FRACTION * BATTERY_WH:.1f} Wh")
    print(f"feasible: {'yes' if plan.feasible else 'no'}")
    return 0 if plan.feasible else 1


if __name__ == "__main__":
    sys.exit(main())
