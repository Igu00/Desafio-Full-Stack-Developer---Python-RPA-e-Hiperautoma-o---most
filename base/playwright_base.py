from playwright.async_api import async_playwright, ElementHandle, Locator, Page
from typing import List
import asyncio


class PlaywrightBase:
    def __init__(self, locators, headless=True):
        self.headless = headless
        self._playwright = None
        self._browser = None
        self.context = None
        self.page = None
        self.locators = locators

    async def iniciar_context(self):
        contexto_ativo = self.context and (not hasattr(self.context, "is_closed") or not self.context.is_closed())
        pagina_ativa = self.page and (not hasattr(self.page, "is_closed") or not self.page.is_closed())

        if contexto_ativo and pagina_ativa:
            return

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            channel="chrome",
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ]
        )
        context_options = {
            "accept_downloads": True,
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "extra_http_headers": {
                "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        }

        if self.headless:
            context_options["viewport"] = {"width": 1920, "height": 1080}
        else:
            context_options["no_viewport"] = True

        self.context = await self._browser.new_context(**context_options)

        self.page = await self.context.new_page()

        # Anti-detecção
        await self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'languages', { get: () => ['pt-BR', 'pt', 'en-US', 'en'] });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            window.chrome = { runtime: {} };
        """)

    async def fechar_browser(self):
        try:
            if self.page and not self.page.is_closed():
                await self.page.close()
        except Exception:
            pass
        try:
            if self.context:
                await self.context.close()
        except Exception:
            pass
        try:
            if self._browser:
                await self._browser.close()
        except Exception:
            pass
        try:
            if self._playwright:
                await self._playwright.stop()
        except Exception:
            pass
        self._browser = None
        self._playwright = None
        self.context = None
        self.page = None

    async def navegar(self, url, timeout=60000):
        await self.page.goto(url, timeout=timeout)

    async def aguardar(self, segundos: float):
        await asyncio.sleep(segundos)

    async def escrever_elemento(self, locator, texto):
        await self.page.fill(locator, texto)

    async def digitar_elemento(self, locator, texto, delay=30):
        await self.page.locator(locator).type(texto, delay=delay)

    async def clicar_elemento(self, locator):
        await self.page.click(locator)

    async def clicar_elemento_force(self, locator):
        await self.page.click(locator, force=True)

    async def clicar_elemento_js(self, locator):
        await self.page.locator(locator).evaluate("element => element.click()")

    async def esperar_carregamento(self):
        await self.page.wait_for_load_state("networkidle")

    async def obter_texto_elemento(self, locator, timeout=10000):
        await self.page.locator(locator).wait_for(state="visible", timeout=timeout)
        return await self.page.locator(locator).inner_text()

    async def obter_todos_textos(self, locator) -> list:
        return await self.page.locator(locator).all_text_contents()

    async def esperar_elemento(self, selector: str, timeout: int = 10000):
        await self.page.wait_for_selector(selector, timeout=timeout)
        return await self.page.query_selector(selector)

    async def esperar_elemento_locator(self, selector: str, timeout: int = 10000) -> Locator:
        locator = self.page.locator(selector)
        await locator.wait_for(timeout=timeout)
        return locator

    async def obter_elementos(self, selector: str, timeout: int = 10000) -> List[ElementHandle]:
        await self.page.wait_for_selector(selector, timeout=timeout)
        return await self.page.query_selector_all(selector)

    async def pegar_elementos_tabela(self, locator):
        await self.page.locator(locator).first.wait_for(state="visible", timeout=15000)
        return await self.page.locator(locator).all()

    async def verifica_existencia_elemento(self, locator, timeout=5000) -> bool:
        try:
            await self.page.wait_for_selector(locator, timeout=timeout)
            return True
        except Exception:
            return False

    async def recarregar_pagina(self):
        await self.page.reload()
        await self.esperar_carregamento()

    async def capturar_screenshot_base64(self) -> str:
        import base64
        screenshot_bytes = await self.page.screenshot(full_page=False)
        return base64.b64encode(screenshot_bytes).decode('utf-8')

    async def selecionar_opcao(self, locator, valor):
        await self.page.locator(locator).select_option(valor)

    async def obter_atributo(self, locator, atributo):
        return await self.page.locator(locator).get_attribute(atributo)

    async def esperar_elemento_desaparecer(self, locator, timeout=30000):
        try:
            await self.page.wait_for_selector(locator, state="hidden", timeout=timeout)
            return True
        except Exception:
            return False

    async def clicar_e_aguardar_navegacao(self, locator, timeout=30000):
        async with self.page.expect_navigation(timeout=timeout):
            await self.page.click(locator)
        await self.esperar_carregamento()
