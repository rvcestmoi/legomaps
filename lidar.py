"""Convert the IGN surface height raster to supported roof columns."""
from collections import defaultdict
from statistics import median


def roof_courses(image, owners, models):
    footprints = defaultdict(list)
    for position, owner in owners.items():
        if owner:
            footprints[owner].append(position)

    result = {}
    used = 0
    for owner, cells in footprints.items():
        samples = {xy: image.getpixel(xy) for xy in cells}
        valid = sorted(h for h in samples.values() if 1.5 <= h <= 350)
        if len(valid) < max(6, len(cells)*.6):
            continue
        model = models[owner]
        mid = median(valid)
        # Reject ground returns along the eaves and isolated high vegetation.
        lo = max(mid*.48,valid[len(valid)//10]-1.5)
        hi = min(mid+max(5,mid*.6),valid[int(len(valid)*.9)]+1.5)
        clean = {xy:h for xy,h in samples.items() if lo <= h <= hi}
        if len(clean) < len(cells)*.55:
            continue
        unit = max(.4,model.pitch*1.2)
        courses = {}
        for x,y in cells:
            # Never mix two adjoining roofs when filtering or filling gaps.
            for radius in (1,2):
                neighbors = [clean[i,j] for i in range(x-radius,x+radius+1)
                             for j in range(y-radius,y+radius+1) if (i,j) in clean]
                if len(neighbors) >= 3:
                    break
            metres = median(neighbors) if neighbors else mid
            courses[x,y] = max(2,min(32,round(metres/unit)))
        # Keep openings below the eaves even on a sloping roof.
        eaves = sorted(courses.values())[len(cells)//10]
        model.walls = max(1,eaves-1)
        result.update(courses)
        used += 1
    return result, used, len(footprints)
