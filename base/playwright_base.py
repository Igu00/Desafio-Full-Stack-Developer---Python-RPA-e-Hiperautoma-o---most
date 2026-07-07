import asyncio
import base64

from playwright.async_api import async_playwright

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

SCRIPT_ANTI_DETECCAO = """
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'languages', { get: () => ['pt-BR', 'pt', 'en-US', 'en'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
    window.chrome = { runtime: {} };
"""

ARGS_NAVEGADOR = [
    "--start-maximized",
    "--disable-blink-features=AutomationControlled",
    "--disable-dev-shm-usage",
    "--no-sandbox",
]


class PlaywrightBase:

    def __init__(self, headless: bool = True):
        self.headless = headless
        self._playwright = None
        self._browser = None
        self.context = None
        self.page = None

    async def iniciar_browser(self):
        self._playwright = await async_playwright().start()

        try:
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless, channel="chrome", args=ARGS_NAVEGADOR
            )
        except Exception:
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless, args=ARGS_NAVEGADOR
            )

        opcoes = {
            "user_agent": USER_AGENT,
            "extra_http_headers": {"Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"},
        }
        if self.headless:
            opcoes["viewport"] = {"width": 1920, "height": 1080}
        else:
            opcoes["no_viewport"] = True

        self.context = await self._browser.new_context(**opcoes)
        self.page = await self.context.new_page()
        await self.page.add_init_script(SCRIPT_ANTI_DETECCAO)

    async def fechar_browser(self):
        for recurso in (self.page, self.context, self._browser):
            try:
                if recurso:
                    await recurso.close()
            except Exception:
                pass
        try:
            if self._playwright:
                await self._playwright.stop()
        except Exception:
            pass
        self.page = None
        self.context = None
        self._browser = None
        self._playwright = None

    async def navegar(self, url: str, timeout: int = 60000):
        await self.page.goto(url, timeout=timeout)

    async def aguardar(self, segundos: float):
        await asyncio.sleep(segundos)

    async def esperar_carregamento(self, timeout: int = 15000):
        try:
            await self.page.wait_for_load_state("networkidle", timeout=timeout)
        except Exception:
            pass

    async def digitar_elemento(self, seletor: str, texto: str, delay: int = 30):
        await self.page.locator(seletor).type(texto, delay=delay)

    async def clicar_elemento_js(self, seletor: str):
        await self.page.locator(seletor).first.evaluate("el => el.click()")

    async def clicar_com_fallback(self, seletor: str):
        try:
            await self.page.locator(seletor).first.click(force=True)
        except Exception:
            await self.clicar_elemento_js(seletor)

    async def obter_texto_elemento(self, seletor: str, timeout: int = 10000) -> str:
        locator = self.page.locator(seletor)
        await locator.wait_for(state="visible", timeout=timeout)
        return await locator.inner_text()

    async def elemento_existe(self, seletor: str, timeout: int = 5000) -> bool:
        try:
            await self.page.wait_for_selector(seletor, timeout=timeout)
            return True
        except Exception:
            return False

    async def capturar_screenshot_base64(self) -> str:
        screenshot = await self.page.screenshot()
        return base64.b64encode(screenshot).decode("utf-8")
