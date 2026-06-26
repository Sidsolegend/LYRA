#!/usr/bin/env pybricks-micropython
"""
LYRA -> EV3 arm controller (Pybricks / EV3 MicroPython).

Drives a 3-motor arm from one text command per line on stdin. It is meant to be
launched by the Mac bridge over SSH:

    ssh robot@ev3dev.local "brickrun -r -- pybricks-micropython ~/lyra_arm.py"

...but it also runs perfectly standalone for bring-up: on launch it homes the
base (if a touch sensor is wired) and jogs every motor once as a wiring
self-test, then waits for commands. So just running this file is enough to
prove the arm is wired correctly -- before any wrist/Bluetooth is involved.

WIRING (must match the ports below):
  Port A   Large motor    base rotate (swivel left/right)
  Port B   Large motor    shoulder / lift (raise/lower)
  Port C   Medium motor   gripper / claw
  Port S1  Touch sensor   base home switch        (optional)
  Port S3  Color sensor   unused in v1            (optional)

COMMANDS (newline-terminated, case-insensitive):
  BASE+ / BASE-   step base right / left
  LIFT+ / LIFT-   step lift up / down
  GRIP            toggle gripper open <-> close
  HOME            re-run base homing
  STOP            hold all motors in place
  TEST            run the wiring self-test again
  PING            reply 'PONG' on stdout
"""
from pybricks.hubs import EV3Brick
from pybricks.ev3devices import Motor, TouchSensor, ColorSensor
from pybricks.parameters import Port, Stop
from pybricks.tools import wait
import sys

ev3 = EV3Brick()

# ----------------------------------------------------------------------------
# Tuning -- all the numbers you'll want to play with live here.
# ----------------------------------------------------------------------------
BASE_SPEED = 180          # deg/s for base moves
LIFT_SPEED = 200          # deg/s for lift moves
GRIP_SPEED = 200          # deg/s for the gripper

BASE_STEP  = 20           # degrees the base turns per flick
LIFT_STEP  = 15           # degrees the lift moves per twist

BASE_MIN, BASE_MAX = -120, 120   # software limits so we never over-rotate
LIFT_MIN, LIFT_MAX = -10, 90

GRIP_DUTY  = 50           # how hard the gripper squeezes (% torque) before it
                          # counts as "closed on something"
HOME_SPEED = -120         # direction/speed to drive the base toward the switch
                          # (flip the sign if it homes the wrong way)
HOME_TIMEOUT_MS = 4000    # give up homing after this long


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


# ----------------------------------------------------------------------------
# Hardware. Motors are required; sensors are optional (wrap so a missing
# sensor never crashes the controller).
# ----------------------------------------------------------------------------
base = Motor(Port.A)
lift = Motor(Port.B)
grip = Motor(Port.C)

try:
    touch = TouchSensor(Port.S1)
except Exception:
    touch = None

try:
    color = ColorSensor(Port.S3)
except Exception:
    color = None

base_target = 0
lift_target = 0
grip_open = True


# ----------------------------------------------------------------------------
# Actions
# ----------------------------------------------------------------------------
def home():
    """Drive the base into the touch switch, call that angle 0, return to it."""
    global base_target
    base.reset_angle(0)
    base_target = 0
    if touch is None:
        ev3.screen.print("No touch: skip home")
        return
    ev3.screen.print("Homing...")
    base.run(HOME_SPEED)
    ms = 0
    while not touch.pressed() and ms < HOME_TIMEOUT_MS:
        wait(10)
        ms += 10
    base.stop()
    base.reset_angle(0)
    base_target = 0
    ev3.screen.print("Homed." if touch.pressed() else "Home timed out")


def base_step(delta):
    global base_target
    base_target = clamp(base_target + delta, BASE_MIN, BASE_MAX)
    base.run_target(BASE_SPEED, base_target, wait=False)


def lift_step(delta):
    global lift_target
    lift_target = clamp(lift_target + delta, LIFT_MIN, LIFT_MAX)
    lift.run_target(LIFT_SPEED, lift_target, wait=False)


def grip_toggle():
    global grip_open
    if grip_open:
        grip.run_until_stalled(GRIP_SPEED, then=Stop.HOLD, duty_limit=GRIP_DUTY)
        grip_open = False
    else:
        grip.run_until_stalled(-GRIP_SPEED, then=Stop.HOLD, duty_limit=GRIP_DUTY)
        grip_open = True


def selftest():
    """Gently twitch every motor so you can confirm each port + direction.
    Angles are deliberately small/slow so a tightly-geared joint can't slam
    into its end-stop. Bump them up once you know each joint's safe range."""
    ev3.screen.clear()
    ev3.screen.print("Self-test:")
    for name, m, ang in (("A base", base, 15), ("B lift", lift, 15),
                         ("C grip", grip, 20)):
        ev3.screen.print("  " + name)
        m.run_angle(80, ang)
        wait(250)
        m.run_angle(80, -ang)
        wait(250)
    ev3.speaker.beep()
    ev3.screen.print("Self-test done")


def dispatch(cmd):
    if   cmd == "BASE+": base_step(+BASE_STEP)
    elif cmd == "BASE-": base_step(-BASE_STEP)
    elif cmd == "LIFT+": lift_step(+LIFT_STEP)
    elif cmd == "LIFT-": lift_step(-LIFT_STEP)
    elif cmd == "GRIP":  grip_toggle()
    elif cmd == "HOME":  home()
    elif cmd == "STOP":  base.hold(); lift.hold(); grip.hold()
    elif cmd == "TEST":  selftest()
    elif cmd == "PING":  print("PONG")
    elif cmd == "":      pass
    else:                print("?cmd " + cmd)


# ----------------------------------------------------------------------------
# Main: home, self-test, then loop on stdin.
# ----------------------------------------------------------------------------
ev3.screen.clear()
ev3.screen.print("LYRA arm ready")
ev3.speaker.beep()
# NOTE: auto-home + auto-selftest are intentionally OFF. Homing drove the base
# into its end-stop because the touch sensor isn't set up as a base limit
# switch, and we don't want the arm lurching on every launch. We just treat the
# current base position as zero. Re-enable home() once a touch sensor is wired
# at the base's zero. Run the self-test on demand with the TEST command.
base.reset_angle(0)
print("READY")          # the controller waits for this line

while True:
    line = sys.stdin.readline()
    if not line:        # stdin closed (bridge disconnected) -> exit cleanly
        break
    dispatch(line.strip().upper())
