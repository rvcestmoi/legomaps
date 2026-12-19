import unittest
from collections import Counter
import app


class Tests(unittest.TestCase):
    def test_plan(self):
        grid = app.demo()
        plan = app.assemble(grid)
        counts = Counter()
        for z, layer in enumerate(plan["steps"]):
            covered = {}
            for brick in layer:
                w, h = brick["w"], brick["h"]
                counts[brick["color"], min(w,h), max(w,h), brick["part"]] += 1
                for i in range(w):
                    for j in range(h):
                        pos = brick["x"]+i, brick["y"]+j
                        self.assertNotIn(pos, covered)
                        covered[pos] = brick["color"]
            self.assertEqual(covered, {(x,y):cell[z] for y,row in enumerate(grid)
                                       for x,cell in enumerate(row) if len(cell)>z})
        self.assertEqual(counts, {tuple(k):v for *k,v in plan["inventory"]})

    def test_center(self):
        self.assertEqual(app.center("https://www.google.com/maps/@48.1,-2.3,17z"), (48.1,-2.3))
        with self.assertRaises(ValueError):
            app.center("91,2")

    def test_road(self):
        ways = [dict(tags={"highway":"primary"}, geometry=[
            dict(lat=0,lon=-.001),dict(lat=0,lon=.001)])]
        grid = app.terrain(ways, 0, 0, 200)
        self.assertEqual(grid[16][16], ["Gris foncé"])

    def test_house_formats(self):
        client = app.app.test_client()
        for n in (32, 64, 96, 128):
            plan = client.post("/plan", data={"demo":"house","studs":n}).get_json()
            self.assertEqual(plan["studs"], n)
            self.assertEqual(sum(b["w"]*b["h"] for b in plan["steps"][0]), n*n)
            self.assertEqual(sum(map(len,plan["steps"])),sum(row[-1] for row in plan["inventory"]))
            if n >= 64:
                self.assertTrue({"Marron","Bleu foncé","Rouge foncé"} <= {row[0] for row in plan["inventory"]})
                roof = [sum(b["w"]*b["h"] for b in layer if b["color"]=="Rouge foncé") for layer in plan["steps"]]
                self.assertGreater(sum(bool(a) for a in roof),2)

    def test_lidar_roofs(self):
        from PIL import Image
        from types import SimpleNamespace
        from lidar import roof_courses
        image = Image.new("F", (12,6), -9999)
        owners = {(x,y):1 if x<6 else 2 for x in range(12) for y in range(6)}
        models = [None, SimpleNamespace(pitch=1), SimpleNamespace(pitch=1)]
        for x in range(6):
            for y in range(6):
                image.putpixel((x,y), 4.8 + x*1.2)
        image.putpixel((2,2), 300)
        courses,used,total = roof_courses(image,owners,models)
        self.assertEqual((used,total),(1,2))
        self.assertLess(courses[0,2],courses[5,2])
        self.assertLess(courses[2,2],10)
        self.assertNotIn((6,2),courses)

    def test_offline_lidar_comparison(self):
        client = app.app.test_client()
        def example(relief):
            return client.post("/plan",data={"demo":"versailles","relief":relief}).get_json()
        measured = example("lidar")
        estimated = example("estimated")
        self.assertIn("LiDAR HD",measured["sources"])
        self.assertNotIn("LiDAR HD",estimated["sources"])
        self.assertNotEqual(len(measured["steps"]),len(estimated["steps"]))

    def test_straight_wall_courses(self):
        import math
        import alignment
        for deg in (-31, 12, 57):
            a = math.radians(deg)
            ring = [(-8,-4),(8,-4),(8,4),(-8,4),(-8,-4)]
            geometry = [dict(lon=(x*math.cos(a)-y*math.sin(a))/111320,
                             lat=-(x*math.sin(a)+y*math.cos(a))/111320) for x,y in ring]
            ways = [dict(tags={"building":"house"}, geometry=geometry)]
            angle = alignment.direction(ways, 0, 0, 40)
            grid = app.terrain(ways,0,0,40,96,angle=angle,align=True)
            layer = app.assemble(grid)["steps"][1]
            studs = {(x,y) for b in layer for x in range(b["x"],b["x"]+b["w"])
                     for y in range(b["y"],b["y"]+b["h"])}
            self.assertTrue(studs)
            self.assertEqual(len(studs),len({x for x,y in studs})*len({y for x,y in studs}))

    def test_aligned_raster(self):
        import alignment, math
        from PIL import Image
        image = Image.new("F",(141,141))
        image.putpixel((90,90),9)
        result = alignment.rotate_raster(image,math.pi/4,141/99,99)
        self.assertEqual(result.getpixel((77,49)),9)
