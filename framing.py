"""Pure portrait projection helpers; no engine or GPU dependency."""
import math


def inside(point, margin_x=.055, margin_y=.055):
    x,y,z=point
    return z>0 and margin_x<=x<=1-margin_x and margin_y<=y<=1-margin_y


def required_fov(points, authored_fov, margin_x=.055, margin_y=.055):
    """Return a constant vertical FOV enclosing projections at the authored lens.
    
    No camera position/target movement. None means a point behind the camera.
    """
    if not points:
        return authored_fov
    if not all(math.isfinite(c) for p in points for c in p):
        raise ValueError('non-finite projection')
    if any(p[2]<=0 for p in points):
        return None
    ratio=max(1.,max(max(abs(x-.5)/(.5-margin_x),abs(y-.5)/(.5-margin_y))
                     for x,y,z in points))
    return math.degrees(2*math.atan(math.tan(math.radians(authored_fov)/2)*ratio))
