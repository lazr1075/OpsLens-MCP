"""Optional browser regression for the installed wheel. No real SSH, profile or model."""

import asyncio
import os
import socket
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.async_api import async_playwright, expect


@asynccontextmanager
async def start(folder, port, *, switch=False):
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-I",
            "-m",
            "opslens_mcp",
            "serve",
            "--demo",
            *(["--switch", "h3c", "--confirm"] if switch else []),
            "--workbuddy",
            "--panel",
            str(folder / "demo.html"),
            "--panel-port",
            str(port),
            "--audit",
            str(folder / "demo.jsonl"),
        ],
    )
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
        await client.initialize()
        info = (await client.call_tool("workbuddy_replay", {})).structuredContent
        assert info["mode"] == "demo"
        yield client, info["files"][0]


async def check(root):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True, executable_path=os.environ.get("CHROME_BIN")
        )
        context = await browser.new_context(viewport={"width": 430, "height": 860})
        page = await context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:100]))
        page.set_default_timeout(14000)
        async with start(root, port) as (client, url):
            bare = url.split("/replay/")[0] + "/replay"
            await page.goto(bare)
            await expect(page.locator("#problem")).to_contain_text("未配对")
            await page.goto(url)
            await expect(page.locator("#link")).to_contain_text("本机在线")
            await expect(page).to_have_url(bare)
            await expect(page).to_have_title("OpsLens MCP · 诊断回放")
            await expect(page.locator(".brand")).to_have_text("OpsLens MCP")
            await client.call_tool("incident", {})
            await expect(page.locator(".item")).to_have_count(1)
            await page.reload()
            await expect(page.locator(".item")).to_have_count(1)
            await expect(page.locator("#pause")).to_be_hidden()
            await page.locator("#launcher").set_input_files(root / "demo.html")
            await expect(page.locator("#pause")).to_be_visible()
            await page.click("#pause")
            await expect(page.locator("#state")).to_have_text("已暂停")
            await page.reload()
            await expect(page.locator("#link")).to_contain_text("本机在线")
            await expect(page.locator("#pause")).to_be_hidden()
            await page.locator("#launcher").set_input_files(root / "demo.html")
            await expect(page.locator("#pause")).to_be_visible()
            print("Sidebar pairing, refresh, operator consent OK", flush=True)
        await expect(page.locator("#link")).to_contain_text("离线")
        async with start(root, port) as (client, next_url):
            assert next_url != url
            await expect(page.locator("#link")).to_contain_text("本机在线", timeout=18000)
            await expect(page.locator("#pause")).to_be_hidden()
            await expect(page.locator(".item")).to_have_count(0)
            await page.click("#past")
            await expect(page.locator(".item")).not_to_have_count(0)
            await page.click("#current")
            await client.call_tool("overview", {})
            await expect(page.locator(".item")).to_have_count(1)
            await expect(page.locator(".item")).to_contain_text("系统概览")
            await page.reload()
            await expect(page.locator(".item")).to_have_count(1)
            print("Restart, same tab, history, role reset and new events OK", flush=True)
            fired = []

            async def fail_once(route):
                if not fired:
                    fired.append(1)
                    await route.fulfill(status=403)
                else:
                    await route.continue_()

            await page.route("**/events", fail_once)
            await page.reload()
            await expect(page.locator("#link")).to_contain_text("本机在线")
            assert fired
            isolated = await browser.new_page()
            await isolated.add_init_script("""for(const k of ['localStorage','sessionStorage']){
              Object.defineProperty(window,k,{get(){throw Error('denied')}})}""")
            await isolated.goto(next_url)
            await expect(isolated.locator(".item")).to_have_count(1)
            await isolated.reload()
            await expect(isolated.locator(".item")).to_have_count(1)
            assert not errors, errors
            print("Transient HTTP 403 and unavailable web storage OK", flush=True)
        async with start(root, port, switch=True) as (client, url):
            panel = await browser.new_page(viewport={"width": 430, "height": 820})
            panel.on("pageerror", lambda e: errors.append(str(e)[:100]))
            await panel.goto(url)
            await expect(panel.locator("#pause")).to_be_hidden()
            await panel.locator("#launcher").set_input_files(root / "demo.html")
            await expect(panel.locator("#pause")).to_be_visible()
            task = asyncio.create_task(client.call_tool("incident", {"sample_seconds": 10}))
            await expect(panel.locator("#approve")).to_be_visible()
            await expect(panel.locator("#detail")).to_contain_text("display transceiver")
            await panel.click("#approve")
            assert (await task).structuredContent["status"] == "ok"
            await expect(panel.locator(".jack")).to_have_count(24)
            await expect(panel.locator(".swReport")).to_contain_text("+58")
            await panel.locator(".jack").nth(2).click()
            await expect(panel.locator(".portNote")).to_contain_text("GE1/0/3")
            for width in (320, 375, 512, 810, 1280):
                await panel.set_viewport_size({"width": width, "height": 900})
                assert await panel.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            print(
                "Switch approval, counter delta, port selection and responsive layout OK",
                flush=True,
            )
        await browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(check(Path(directory)))
