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
    page.route("**/plan", lambda route: route.fulfill(json=legacy))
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

