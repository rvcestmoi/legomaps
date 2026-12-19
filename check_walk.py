"""Walk across a tile seam and back on an unobstructed, offline test street."""
import threading
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from app import app, COLORS

with make_server("127.0.0.1",0,app,threaded=True) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(channel="msedge",headless=True)
    page=browser.new_page(viewport={"width":640,"height":480})
    errors=[]
    requests=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    def street(route):
        requests.append(route.request.post_data)
        route.fulfill(json={"cells":[str(list(COLORS).index("Gris foncé"))]*(192**2),
                            "palette":list(COLORS),"sources":"Test"})
    page.route("**/walk",street)
    page.goto(f"http://127.0.0.1:{server.server_port}")
    page.click("#startWalk")
    page.wait_for_selector("#position:not(:empty)",timeout=7000)
    def latitude():
        return float(page.inner_text("#position").split(",")[0])
    start=latitude()
    page.keyboard.down("Shift")
    page.keyboard.down("z")
    page.wait_for_function("parseFloat(document.querySelector('#position').textContent)>"+str(start+98/111320),timeout=45000)
    page.keyboard.up("z")
    assert len(requests)==2
    page.keyboard.down("s")
    page.wait_for_function("parseFloat(document.querySelector('#position').textContent)<"+str(start+90/111320),timeout=8000)
    page.keyboard.up("s")
    page.keyboard.up("Shift")
    assert len(requests)==2
    page.keyboard.press("Escape")
    assert not page.locator("#walk").is_visible()
    assert not errors,errors
    print("Aller-retour OK, deux requêtes")
    browser.close()
    server.shutdown()
