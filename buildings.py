"""Building profiles measured in studs and full brick courses."""
import math
import re
from dataclasses import dataclass

HOUSES = {"house", "detached", "semidetached_house", "terrace", "bungalow", "residential"}
ROOFS = {"red": "Rouge foncé", "brown": "Rouge foncé", "#ff0000": "Rouge foncé",
         "grey": "Gris clair", "gray": "Gris clair", "black": "Gris foncé",
         "blue": "Bleu foncé", "green": "Vert"}


def number(tags, key, default):
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*m?", str(tags.get(key, "")).strip())
    return float(match[1].replace(",", ".")) if match else default


@dataclass
class Building:
    tags: dict
    points: list
    pitch: float

    def __post_init__(self):
        t = self.tags
        kind = t.get("building", t.get("building:part"))
        house = kind in HOUSES or (kind == "yes" and self.area() < 220)
        civic = kind in ("civic", "cathedral", "church", "townhall")
        self.wall = {"yellow": "Beige", "red": "Rouge foncé", "grey": "Gris clair"}.get(
            t.get("building:colour"), "Blanc")
        self.roof = ROOFS.get(t.get("roof:colour"), "Rouge foncé" if house else
                              "Bleu foncé" if civic else "Gris clair")
        self.shape = t.get("roof:shape", "gabled" if house else "flat")
        edges = [(b[0]-a[0], b[1]-a[1]) for a,b in zip(self.points,self.points[1:])]
        dx,dy = max(edges, key=lambda e: math.hypot(*e))
        if t.get("roof:orientation") == "across":
            dx,dy = -dy,dx
        length = math.hypot(dx,dy) or 1
        self.axis = dx/length, dy/length
        us,vs = zip(*(self.local(x/6,y/6) for x,y in self.points))
        self.bounds = min(us), max(us), min(vs), max(vs)
        span = max(vs)-min(vs)
        default_levels = 2 if house else 1 if kind in ("garage","shed","garages") else 5 if kind in ("apartments","office") else 3
        levels = number(t,"building:levels",default_levels)
        unit = max(.4, self.pitch*1.2)
        slope = self.shape in ("gabled","hipped","pyramidal","half-hipped","skillion")
        rise = number(t,"roof:height",min(3,span*self.pitch*.3)) if slope else 0
        total = number(t,"height",number(t,"eaves",levels*3.1)+rise)
        height = max(2,min(22,round(total/unit)))
        if house and self.pitch <= 1.65:
            height = max(height, 4 if slope else 3)
        self.rise = min(height-2, max(int(slope and rise>0),round(rise/unit)), 6)
        self.walls = max(1,height-self.rise-1)
        self.floor = max(2,round(self.walls/max(1,levels)))
        self.garage = kind in ("garage", "garages")
        self.door = None
        self.detail = self.pitch <= 1.65 and self.walls >= 2 and kind not in ("garage","shed","roof")

    def area(self):
        return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(self.points,self.points[1:]))) * (self.pitch/6)**2 / 2

    def local(self,x,y):
        a,b = self.axis
        return x*a+y*b, y*a-x*b

    def column(self,x,y,edge,measured=None):
        u,v = self.local(x+.5,y+.5)
        left,right,low,high = self.bounds
        a = (u-left)/max(.01,right-left)
        b = (v-low)/max(.01,high-low)
        profile = 1-abs(2*b-1)
        if self.shape in ("hipped","pyramidal","half-hipped"):
            profile = min(profile,1-abs(2*a-1))
        elif self.shape == "skillion":
            profile = b
        extra = round(self.rise*max(0,profile))
        col = [self.wall]*self.walls
        if edge and self.garage and self.door and y == self.door[1] and abs(x-self.door[0])*self.pitch <= 1.6:
            for z in range(min(self.walls,max(1,round(2.3/self.pitch/1.2)))):
                col[z] = "Gris clair"
        if edge and self.detail:
            lateral = min(v-low,high-v) <= min(u-left,right-u)
            along, width = (u-left,right-left) if lateral else (v-low,high-low)
            spacing = max(2,round(3/self.pitch))
            bays = max(1, round(width/spacing))
            offset = abs((along*bays/max(.01,width))%1-.5)
            if offset <= .24 and .85 < along < width-.85:
                for z in range(1,self.walls):
                    if z%self.floor in (1,2) and z%self.floor < max(2,self.floor-1):
                        col[z] = "Bleu foncé"
            if self.door == (x,y):
                for z in range(min(self.walls,max(2,round(2/self.pitch/1.2)))):
                    col[z] = "Marron"
        if measured is not None:
            walls = col[:measured-1]
            return walls + [self.wall]*(measured-1-len(walls)) + [self.roof]
        if self.shape == "gabled":
            return col + [self.wall]*extra + [self.roof]
        return col + [self.roof]*(extra+1)
