from playwright.sync_api import sync_playwright
from app import app
from werkzeug.serving import make_server
import threading
server=make_server('127.0.0.1',0,app)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page()
    page.on('pageerror',lambda e: print(e))
    page.goto(f'http://127.0.0.1:{server.server_port}')
    page.wait_for_selector('#total',timeout=4000)
    print(page.inner_text('#total'))
    page.select_option('#step','2')
    with page.expect_download() as dl:
        page.click('#csv')
    print(dl.value.suggested_filename,len(page.pdf()))
    # Simulate the old HTML and a 32x32 response without the studs field.
    from app import assemble
    legacy = assemble([[["Beige"] for _ in range(32)] for _ in range(32)])
    legacy.pop("studs")
    requests = []
    def reply(route):
        requests.append(route.request.post_data)
        route.fulfill(json=legacy)
    page.route("**/plan",reply)
    page.click("#flat")
    page.evaluate("document.getElementById('preview').focus()")
    before = page.input_value("#coords")
    for _ in range(3):
        page.keyboard.press("ArrowRight")
    page.wait_for_function("document.getElementById('total').textContent==='128 briques'",timeout=5000)
    assert len(requests)==1
    assert page.inner_text("#flat")=="Perspective"
    assert page.input_value("#coords")!=before
    assert page.input_value("#coords") in requests[0]
    assert page.locator("#step option").count()==1
    assert page.locator("#items tr").count()==1
    page.click("#rotate")
    page.locator("#preview").scroll_into_view_if_needed()
    box=page.locator("#preview").bounding_box()
    x,y=box["x"]+box["width"]/2,box["y"]+box["height"]/2
    before=page.input_value("#coords")
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+55,y,steps=6)
    assert page.evaluate("document.querySelector('#preview').style.objectPosition")
    page.mouse.up()
    page.wait_for_function("document.getElementById('moveStatus').textContent===''",timeout=5000)
    after=page.input_value("#coords")
    assert len(requests)==2 and after in requests[1]
    assert float(after.split(',')[0])<float(before.split(',')[0])
    page.focus("#coords")
    page.keyboard.press("ArrowLeft")
    assert page.input_value("#coords")==after
    print("Navigation OK")
    page.evaluate("""() => {
        for(const id of ['format','bases','rotate','flat','zoom','orientation'])
            document.getElementById(id).remove()
        return generate(true)
    }""")
    assert not page.inner_text("#status"), page.inner_text("#status")
    assert page.inner_text("#total") == "128 briques"
    assert page.locator("#detail canvas").evaluate("c=>c.width") == 1040
    print("Legacy 32x32 OK")
    browser.close()
server.shutdown()
server.server_close()

