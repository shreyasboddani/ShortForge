"""Distance driven two-link gait for the Classic block rig. All distances are in rig units."""
import math


def walk_pose(distance, fraction, running=False, lead=0):
    # One stance travels one step. Put the plant in world space by cancelling root travel
    # in the hip frame. Keep the mid-stance knee slightly flexed to avoid a straight-leg pop.
    steps = max(1, math.ceil(distance / (.39 if running else .33)))
    length = distance / steps
    phase = fraction * steps + lead
    u = phase % 1
    y = length * (u - .5)
    depth = math.sqrt(.438 ** 2 - y*y)
    legs = []
    for index in range(2):
        swinging = (int(phase) + index) % 2
        if swinging:
            # Foot travels two step lengths between plants, with zero endpoint speed.
            offset = y + length * (1 - 2*u*u*(3-2*u))
            height = (.128 if running else .079) * math.sin(math.pi*u)**2
        else:
            offset, height = y, 0.
        a, b = .219, .226
        vertical = depth - height
        radius = math.hypot(offset,vertical)
        knee = math.acos(min(1., (radius*radius-a*a-b*b)/(2*a*b)))
        hip = math.atan2(offset,vertical) - math.atan2(b*math.sin(knee), a+b*math.cos(knee))
        legs.append((hip, knee, -hip-knee))
    return depth + .1275 - .56, phase * math.pi, legs
