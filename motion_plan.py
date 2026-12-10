"""Deterministic 30 FPS locomotion preparation, no engine or model dependency.

Route on the horizontal plane around declared solid boxes and conservative
character footprints. A fixed, explicit destination never changes. Unsatisfiable
routes fail rather than walking through walls. This is not a physics simulator.
"""
from math import atan2, degrees, radians, hypot, pi, sin, cos, ceil, sqrt
from heapq import heappop, heappush


def _inside(p, rect):
    return rect[0] < p[0] < rect[2] and rect[1] < p[1] < rect[3]


def segment_clear(a, b, rectangles):
    # Slab intersection against slightly shrunken open interiors: boundary travel
    # is allowed because the rectangles already include a safety clearance.
    for x0, z0, x1, z1 in rectangles:
        lo, hi = 0., 1.
        for origin, dest, low, high in ((a[0], b[0], x0+1e-6, x1-1e-6),
                                        (a[1], b[1], z0+1e-6, z1-1e-6)):
            d = dest-origin
            if abs(d) < 1e-10:
                if not low <= origin <= high:
                    lo, hi = 1., 0.
                    break
            else:
                t0, t1 = sorted(((low-origin)/d,(high-origin)/d))
                lo, hi = max(lo,t0),min(hi,t1)
        if lo <= hi:
            return False
    return True


def route(a, b, rectangles):
    """Visibility graph over obstacle corners, shortest collision-free polyline."""
    if any(_inside(p,r) for p in (a,b) for r in rectangles):
        raise ValueError('movement endpoint intersects an inflated collision obstacle')
    if segment_clear(a,b,rectangles):
        return [a,b]
    nodes = [a,b]
    for x0,z0,x1,z1 in rectangles:
        nodes.extend(p for p in ((x0,z0),(x0,z1),(x1,z0),(x1,z1))
                     if not any(_inside(p,r) for r in rectangles))
    # Keep complexity bounded for large, accidentally over-specified sets.
    if len(nodes) > 514:
        raise ValueError('too many collision corners; simplify authored obstacle bounds')
    best, parent = {0:0.}, {}
    queue = [(0.,0)]
    while queue:
        cost,i = heappop(queue)
        if cost != best[i]:
            continue
        if i == 1:
            path = [nodes[i]]
            while i:
                i = parent[i]
                path.append(nodes[i])
            return list(reversed(path))
        for j,p in enumerate(nodes):
            if i == j or not segment_clear(nodes[i],p,rectangles):
                continue
            candidate = cost+hypot(p[0]-nodes[i][0],p[1]-nodes[i][1])
            if candidate < best.get(j,float('inf')):
                best[j],parent[j] = candidate,i
                heappush(queue,(candidate,j))
    raise ValueError('no clear route to authored destination')


def _sample(path, amount):
    lengths = [hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(path,path[1:])]
    total = sum(lengths)
    distance = total*max(0.,min(1.,amount))
    for i,length in enumerate(lengths):
        if length > 1e-8 and (distance <= length or i == len(lengths)-1):
            a,b = path[i],path[i+1]
            t = min(1.,distance/length)
            return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t),degrees(atan2(a[0]-b[0],a[1]-b[1]))
        distance -= length
    return path[-1],0.


def _smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def _angle(a,b,t):
    return a+((b-a+180)%360-180)*t


def _foot(position,yaw,side,scale):
    angle=yaw*pi/180
    offset=side*.18*scale
    return [position[0]+cos(angle)*offset,position[1]+.10*scale,position[2]-sin(angle)*offset]


def gait(path, origin, destination, start_yaw, end_yaw, follow_heading, count, stride, scale, running=False):
    """Return world-space roots and planted-foot targets, alternating smooth swings.

    End feet at the authored destination. No phase is tied to wall-clock time.
    """
    length=sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(path,path[1:]))
    if count < 2 and length > .005:
        raise ValueError('movement needs at least two frames')
    roots=[]
    for i in range(count):
        t=i/max(1,count-1)
        p,yaw=_sample(path,_smooth(t))
        heading=_angle(start_yaw,yaw,_smooth(min(1.,t*5))) if follow_heading and length>.005 else start_yaw
        if end_yaw is not None:
            heading=_angle(heading,end_yaw,_smooth(max(0.,(t-.8)*5))) if follow_heading else _angle(start_yaw,end_yaw,_smooth(t))
        roots.append(([p[0],origin[1]+(destination[1]-origin[1])*_smooth(t),p[1]],heading))
    # Alternate stance/swing. Each foot stays world-locked until its next swing.
    # Increase step count rather than overextending the short block-avatar legs.
    steps=max(2,ceil(length/max(.12,min(stride,.38*scale)))+1)
    if steps%2:
        steps+=1
    if length>.005 and count-1 < steps*2:
        raise ValueError('not enough word-timed frames for a grounded gait; shorten route or extend the beat')
    feet={s:[_foot(roots[0][0],roots[0][1],s,scale) for _ in roots] for s in (-1,1)}
    if length>.005:
        current={s:feet[s][0][:] for s in feet}
        for k in range(steps):
            side=-1 if k%2==0 else 1
            first=round(k*(count-1)/steps)
            last=round((k+1)*(count-1)/steps)
            # Land ahead of the root until the final two steps, which settle at destination.
            landing=count-1 if k>=steps-2 else min(count-1,round((k+1.5)*(count-1)/steps))
            target=_foot(*roots[landing],side,scale)
            old=current[side][:]
            for i in range(first,last+1):
                t=(i-first)/max(1,last-first)
                q=_smooth(t)
                foot=[a+(b-a)*q for a,b in zip(old,target)]
                if i == last:
                    foot = target[:]
                else:
                    foot[1]+=sin(pi*t)*(.16 if running else .095)*scale
                feet[side][i]=foot
            current[side]=target
            for i in range(last+1,count):
                feet[side][i]=target[:]
    return [{'position':p,'yaw':yaw,'left_foot':feet[-1][i],'right_foot':feet[1][i]}
            for i,(p,yaw) in enumerate(roots)]


def _solid_rect(piece, radius, floor_y, actor_height):
    """Conservative rotation-independent horizontal footprint for solid geometry.

    Use explicit collision_boxes for tighter bounds. A marked piece is enclosed
    in its bounding sphere so arbitrary Euler rotations cannot understate it.
    Unmarked decorative/floor geometry is intentionally nonblocking.
    """
    if not piece.solid:
        return None
    if piece.shape=='asset':
        raise ValueError('solid external asset requires explicit collision_boxes; native bounds are not known')
    half=[v/2 for v in piece.size]
    x,y,z=piece.position
    if any(abs(v)>1e-7 for v in piece.rotation_degrees):
        extent=sqrt(sum(v*v for v in half))
        half=[extent,extent,extent]
    if y+half[1]<=floor_y+.08 or y-half[1]>=floor_y+actor_height:
        return None
    return (x-half[0]-radius,z-half[2]-radius,x+half[0]+radius,z+half[2]+radius)


def prepare_motion(manifest,timed):
    """Compile per-action frame tables. Other actors are conservatively obstacles.

    Static bounds plus start/end footprints prevent most actor crossings. Verify
    actual simultaneous root trajectories separately; fail on unresolved crossing.
    """
    beat=timed.beat
    scene=next(s for s in manifest.sets if s.id==beat.set_id)
    scales={a.id:a.body_scale for a in manifest.cast}
    origins={a.cast_id:list(a.position) for a in beat.actors}
    yaws={a.cast_id:a.facing_degrees for a in beat.actors}
    plans={}
    paths_by_actor={a.cast_id:[] for a in beat.actors}
    for index,action in enumerate(beat.actions):
        actor=action.actor_id
        if action.end_position is not None:
            paths_by_actor[actor].append(action.end_position)
    for index,action in enumerate(beat.actions):
        actor=action.actor_id
        origin=origins[actor]
        if action.motion in ('walk','run'):
            destination=action.end_position
            scale=scales[actor]
            if abs(origin[1]-destination[1])>.015 or any(abs(p[1]-origin[1])>.015 for p in action.waypoints):
                raise ValueError(f'{beat.id}: grounded gait requires level terrain; use explicit pose motion for stairs/jumps')
            radius=.54*scale+.045
            rects=[]
            if action.avoid_collisions:
                for piece in scene.pieces:
                    rect=_solid_rect(piece,radius,origin[1],1.95*scale)
                    if rect is not None:
                        rects.append(rect)
                for box in scene.collision_boxes:
                    if box.maximum[1] > origin[1]+.08 and box.minimum[1] < origin[1]+1.95*scale:
                        rects.append((box.minimum[0]-radius,box.minimum[2]-radius,box.maximum[0]+radius,box.maximum[2]+radius))
                for other in beat.actors:
                    if other.cast_id==actor or abs(other.position[1]-origin[1])>1.:
                        continue
                    r=radius+.54*scales[other.cast_id]
                    for point in [other.position,*paths_by_actor[other.cast_id]]:
                        rects.append((point[0]-r,point[2]-r,point[0]+r,point[2]+r))
            path=[(origin[0],origin[2])]
            try:
                for waypoint in [*action.waypoints,destination]:
                    path.extend(route(path[-1],(waypoint[0],waypoint[2]),rects)[1:])
                start,end=timed.event_frames(action.word_start,action.word_end)
                frames=gait(path,origin,destination,yaws[actor],action.end_facing_degrees,
                            action.follow_heading,end-start,action.stride,scale,action.motion=='run')
            except ValueError as error:
                raise ValueError(f'{beat.id}/{actor}: {error}') from error
            plans[str(index)]={'start':start,'frames':frames}
            yaws[actor]=frames[-1]['yaw']
        elif action.end_facing_degrees is not None:
            yaws[actor]=action.end_facing_degrees
        if action.end_position is not None:
            origins[actor]=list(action.end_position)
    # Test actual root trajectories on the frame grid, including authored pose moves.
    previous = None
    for frame in range(timed.start_frame,timed.end_frame):
        positions={a.cast_id:list(a.position) for a in beat.actors}
        for i,action in enumerate(beat.actions):
            start,end=timed.event_frames(action.word_start,action.word_end)
            if frame<start or action.end_position is None:
                continue
            plan=plans.get(str(i))
            if plan:
                positions[action.actor_id]=plan['frames'][min(frame-start,len(plan['frames'])-1)]['position']
            else:
                t=_smooth((frame-start)/max(1,end-start-1)) if end-start>1 else 1.
                positions[action.actor_id]=[a+(b-a)*t for a,b in zip(positions[action.actor_id],action.end_position)]
        for i,a in enumerate(beat.actors):
            for b in beat.actors[i+1:]:
                p,q=positions[a.cast_id],positions[b.cast_id]
                if abs(p[1]-q[1])>=.8:
                    continue
                separation=(p[0]-q[0],p[2]-q[2])
                distance=hypot(*separation)
                if previous is not None:
                    ap,bp=previous[a.cast_id],previous[b.cast_id]
                    start=(ap[0]-bp[0],ap[2]-bp[2])
                    delta=(separation[0]-start[0],separation[1]-start[1])
                    norm=delta[0]**2+delta[1]**2
                    t=max(0.,min(1.,-(start[0]*delta[0]+start[1]*delta[1])/norm)) if norm else 0.
                    if abs(ap[1]-bp[1])<.8:
                        distance=min(distance,hypot(start[0]+t*delta[0],start[1]+t*delta[1]))
                if distance<.43*(scales[a.cast_id]+scales[b.cast_id]):
                    raise ValueError(f'{beat.id}: unresolved character collision {a.cast_id}/{b.cast_id} at frame {frame}; author a clear route or separate the actions')
        previous=positions
    return plans
