"""Orient the stud grid before sampling all map layers."""
import math
from PIL import Image


def local(point, lat, lon):
    return ((point["lon"]-lon)*111320*math.cos(math.radians(lat)),
            (lat-point["lat"])*111320)


def direction(ways, lat, lon, size):
    """Use the longest facade of the footprint containing or nearest the centre."""
    candidates = []
    for way in ways:
        tags = way.get("tags", {})
        if tags.get("building") in (None, "no", "roof"):
            continue
        points = [local(p,lat,lon) for p in way["geometry"]]
        if len(points)<4 or points[0]!=points[-1]:
            continue
        inside = False
        distance = math.inf
        longest = 0
        for (x,y),(u,v) in zip(points,points[1:]):
            dx,dy = u-x,v-y
            length = math.hypot(dx,dy)
            if not length:
                continue
            if (y>0)!=(v>0) and x-y*dx/dy>0:
                inside = not inside
            t = max(0,min(1,-(x*dx+y*dy)/length**2))
            distance = min(distance, math.hypot(x+t*dx,y+t*dy))
            if length>longest:
                longest = length
                angle = math.remainder(math.atan2(dy,dx),math.pi/2)
        if longest>=2 and (inside or distance<size/2):
            candidates.append((0 if inside else distance,-longest,angle))
    return min(candidates)[2] if candidates else 0.0


def rotate_raster(image, angle, ratio, output):
    if image is None or (not angle and ratio==1):
        return image
    # Inverse mapping from target pixel centres to the expanded north-up image.
    k = image.width/(ratio*output)
    c,s = math.cos(angle)*k,math.sin(angle)*k
    matrix = (c,-s,(image.width-output*(c-s))/2,
              s,c,(image.height-output*(s+c))/2)
    method = Image.Resampling.NEAREST if image.mode=="F" else Image.Resampling.BILINEAR
    return image.transform((output,output),Image.Transform.AFFINE,matrix,method)


def straighten(points):
    """Snap nearly axial wall runs within half a stud on the 6x subgrid."""
    if len(points)<4 or points[0]!=points[-1]:
        return points
    vertices = [list(p) for p in points[:-1]]
    for axis in (0,1):
        for i,b in enumerate(points[1:]):
            a = points[i]
            drift = abs(a[axis]-b[axis])
            length = abs(a[1-axis]-b[1-axis])
            if drift <= 3 and length >= 8*drift and length>=6:
                level = round((a[axis]+b[axis])/2)
                vertices[i][axis] = vertices[(i+1)%len(vertices)][axis] = level
    return [tuple(v) for v in vertices+[vertices[0]]]
