// Pictures of the package at work. Run after tests/in_checkmk.py.
import { mkdirSync } from "node:fs";
import { chromium } from "playwright";

mkdirSync("out", { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const base = "http://localhost:8080/cmk/check_mk/";
await page.goto(base);
await page.fill("input[name=_username]", "cmkadmin");
await page.fill("input[name=_password]", "test-pass-1");
await page.click("#_login");
await page.waitForTimeout(4000);
const shot = async (name, url) => {
	await page.goto(base + url);
	await page.waitForTimeout(5000);
	await page.screenshot({ path: `out/${name}.png` });
};
await shot("service", "view.py?host=web-1&service=Disk+%2Fvar&site=cmk&view_name=service");
await shot("comments", "view.py?view_name=comments");
await shot("form", "wato.py?mode=edit_notification_parameter&method=automatio");
await shot("parameters", "wato.py?mode=notification_parameters&method=automatio");
await browser.close();
