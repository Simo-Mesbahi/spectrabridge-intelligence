from playwright.sync_api import sync_playwright
import sys,json
from pathlib import Path
url=sys.argv[1] if len(sys.argv)>1 else "https://spectrabridge-intelligence.pages.dev"
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":1000})
    errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
    page.goto(url,wait_until="networkidle",timeout=45000)
    page.get_by_role("heading",name="Scientific workbench").wait_for(timeout=20000)
    assert page.get_by_text("239,733",exact=True).count()==1
    page.screenshot(path="/tmp/spectrabridge-desktop.png")
    for name in ["Instruments","Import center","Samples","Spectral explorer","Signal processing","Chemometrics","Reference search","Model evaluation","Data quality","Interoperability","Provenance","Scientific review","Evidence center","Exports","Overview"]:
        page.get_by_role("button",name=name,exact=False).first.click()
        page.get_by_role("heading",name=name if name!="Overview" else "Scientific workbench",exact=True).first.wait_for()
    page.get_by_role("button",name="Samples").click()
    page.get_by_placeholder("Search samples").fill("wheat:1")
    assert page.locator("tbody tr").count()>0
    page.get_by_role("button",name="Import center").click()
    page.locator('input[type=file]').set_input_files({"name":"local.csv","mimeType":"text/csv","buffer":b"x,y\n1,2\n2,3"})
    page.get_by_role("button",name="Import and validate").click()
    page.get_by_role("heading",name="Accepted",exact=False).wait_for()
    for code,label in [("fr","Vue d’ensemble"),("de","Übersicht"),("lb","Iwwersiicht"),("nl","Overzicht")]:
        page.get_by_label("Language").select_option(code);assert page.get_by_role("button",name=label,exact=False).count()==1
    page.get_by_label("Language").select_option("en");page.get_by_role("button",name="Overview").click()
    page.set_viewport_size({"width":390,"height":844});page.screenshot(path="/tmp/spectrabridge-mobile.png")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors,errors
    browser.close()
    report={"url":url,"status":"passed","checks":["overview real KPI","15 navigation views","search sample","browser XY import","four alternate languages","mobile viewport width","no uncaught page errors"],"viewport":[1440,390]}
    print(json.dumps(report));Path("docs/browser-test.json").write_text(json.dumps(report,indent=2))
