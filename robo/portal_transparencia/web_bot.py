import base64

from base.playwright_base import PlaywrightBase
from log import obter_logger
from robo.portal_transparencia.locators import Locators, FILTROS_DISPONIVEIS

URL_BASE = "https://portaldatransparencia.gov.br"
URL_PORTAL = f"{URL_BASE}/pessoa/visao-geral"


class WebBot(PlaywrightBase):

    def __init__(self, headless: bool = True):
        super().__init__(headless=headless)
        self.logger = obter_logger("web_bot")

    async def iniciar(self):
        await self.iniciar_browser()

    async def finalizar(self):
        await self.fechar_browser()

    async def remover_cookie_bar(self):
        try:
            await self.page.evaluate("""
                document.querySelector('#footer-brasil')?.remove();
                document.querySelector('.cookiebar')?.remove();
                document.querySelector('#cookiebar')?.remove();
            """)
        except Exception:
            pass

    async def verificar_captcha(self):
        if await self.page.locator(Locators.BOTAO_CAPTCHA).count():
            raise Exception("Captcha detectado - não foi possível continuar a automação")

    async def acessar_portal(self):
        await self.navegar(URL_PORTAL)
        await self.esperar_carregamento()
        await self.remover_cookie_bar()
        await self.verificar_captcha()
        await self.clicar_com_fallback(Locators.BOTAO_ACESSAR_BUSCA)
        await self.esperar_carregamento()

    async def realizar_busca(self, termo_busca: str, filtro: str = None):
        await self.remover_cookie_bar()
        await self.page.wait_for_selector(Locators.INPUT_BUSCA, timeout=15000)
        await self.digitar_elemento(Locators.INPUT_BUSCA, termo_busca)

        if filtro:
            await self._aplicar_filtro(filtro)

        await self.clicar_elemento_js(Locators.BOTAO_CONSULTAR)
        await self.esperar_carregamento()
        await self.elemento_existe(Locators.CONTAINER_RESULTADOS, timeout=20000)

    async def _aplicar_filtro(self, filtro: str):
        seletor_filtro = FILTROS_DISPONIVEIS.get(filtro)
        if not seletor_filtro:
            self.logger.warning(f"Filtro '{filtro}' não reconhecido, busca seguirá sem filtro")
            return

        await self.clicar_elemento_js(Locators.BOTAO_EXPANDIR_FILTROS)
        await self.aguardar(1)
        await self.clicar_elemento_js(seletor_filtro)
        await self.aguardar(0.5)
        self.logger.info(f"Filtro aplicado: {filtro}")

    async def acessar_primeiro_resultado(self) -> bool:
        await self.remover_cookie_bar()

        if await self.elemento_existe(Locators.CONTADOR_RESULTADOS, timeout=10000):
            total = (await self.obter_texto_elemento(Locators.CONTADOR_RESULTADOS)).strip()
            if total == "0":
                self.logger.warning("Busca retornou 0 resultados")
                return False

        existe = await self.elemento_existe(Locators.LINK_PRIMEIRO_RESULTADO, timeout=10000)
        if not existe:
            self.logger.warning("Nenhum resultado encontrado para a busca")
            return False

        await self.clicar_com_fallback(Locators.LINK_PRIMEIRO_RESULTADO)
        await self.esperar_carregamento()
        await self.aguardar(0.5)
        return True

    async def coletar_dados_pessoa(self) -> dict:
        dados = {"nome": "", "cpf": "", "localidade": ""}
        campos = [
            ("nome", Locators.CAMPO_NOME, 10000),
            ("cpf", Locators.CAMPO_CPF, 5000),
            ("localidade", Locators.CAMPO_LOCALIDADE, 5000),
        ]

        for chave, seletor, timeout in campos:
            try:
                texto = await self.obter_texto_elemento(seletor, timeout=timeout)
                dados[chave] = texto.strip()
            except Exception:
                self.logger.warning(f"Campo '{chave}' não encontrado na página")

        return dados

    async def capturar_evidencia(self) -> str:
        return await self.capturar_screenshot_base64()

    async def expandir_recebimentos(self) -> bool:
        await self.remover_cookie_bar()

        existe = await self.elemento_existe(Locators.BOTAO_EXPANDIR_RECEBIMENTOS, timeout=8000)
        if not existe:
            self.logger.warning("Seção de recebimentos de recursos não encontrada")
            return False

        await self.clicar_com_fallback(Locators.BOTAO_EXPANDIR_RECEBIMENTOS)
        await self.aguardar(1)
        return True

    async def coletar_beneficios_resumo(self) -> list:
        beneficios = []

        existe = await self.elemento_existe(Locators.BLOCOS_BENEFICIO, timeout=8000)
        if not existe:
            self.logger.info("Nenhum benefício encontrado")
            return beneficios

        blocos = await self.page.locator(Locators.BLOCOS_BENEFICIO).all()
        for bloco in blocos:
            try:
                responsivo = bloco.locator("div.responsive")
                tipo_recurso = (await responsivo.locator("strong").first.inner_text()).strip()

                for linha in await responsivo.locator("tbody tr").all():
                    beneficio = await self._ler_linha_beneficio(linha, tipo_recurso)
                    beneficios.append(beneficio)
            except Exception as e:
                self.logger.error(f"Erro ao ler bloco de benefício: {e}")

        return beneficios

    async def _ler_linha_beneficio(self, linha, tipo_recurso: str) -> dict:
        beneficio = {
            "tipo_recurso": tipo_recurso,
            "nis": "",
            "nome_beneficiario": "",
            "valor_recebido": "",
            "link_detalhar": "",
        }

        colunas = await linha.locator("td").all()
        try:
            beneficio["link_detalhar"] = await colunas[0].locator("a.br-button").get_attribute("href") or ""
        except Exception:
            pass

        campos = [("nis", 1), ("nome_beneficiario", 2), ("valor_recebido", 3)]
        for chave, indice in campos:
            try:
                beneficio[chave] = (await colunas[indice].inner_text()).strip()
            except Exception:
                pass

        return beneficio

    async def acessar_detalhe_beneficio(self, link: str) -> bool:
        if not link:
            return False

        url = link if link.startswith("http") else f"{URL_BASE}{link}"
        await self.navegar(url)
        await self.esperar_carregamento()
        await self.remover_cookie_bar()
        await self.verificar_captcha()
        return True

    async def capturar_detalhe_beneficio_base64(self) -> str:
        existe = await self.elemento_existe(Locators.ACCORDION_DETALHE, timeout=10000)
        if not existe:
            self.logger.warning("Seção de detalhe do benefício não encontrada")
            return ""

        screenshot = await self.page.locator(Locators.ACCORDION_DETALHE).first.screenshot()
        return base64.b64encode(screenshot).decode("utf-8")

    async def coletar_parcelas_detalhe(self) -> list:
        parcelas = []

        existe = await self.elemento_existe(Locators.TABELA_DETALHE, timeout=10000)
        if not existe:
            return parcelas

        for tabela in await self.page.locator(Locators.TABELA_DETALHE).all():
            if not await tabela.is_visible():
                continue
            id_tabela = await tabela.get_attribute("id")
            parcelas.extend(await self._coletar_parcelas_tabela(id_tabela))

        return parcelas

    async def _coletar_parcelas_tabela(self, id_tabela: str) -> list:
        parcelas = []
        await self._ampliar_tamanho_pagina(id_tabela)
        headers = await self._coletar_headers_tabela(id_tabela)

        pagina_anterior = None
        for _ in range(50):
            pagina = await self._coletar_parcelas_pagina(id_tabela, headers)
            if pagina == pagina_anterior:
                break
            parcelas.extend(pagina)
            pagina_anterior = pagina
            if not await self._ir_para_proxima_pagina(id_tabela):
                break

        return parcelas

    async def _ampliar_tamanho_pagina(self, id_tabela: str):
        try:
            seletor = Locators.SELECT_TAMANHO_PAGINA.format(id=id_tabela)
            await self.page.locator(seletor).select_option("30")
            await self.aguardar(1.5)
        except Exception:
            pass

    async def _coletar_headers_tabela(self, id_tabela: str) -> list:
        headers = []
        seletor = Locators.HEADERS_TABELA.format(id=id_tabela)
        for header in await self.page.locator(seletor).all():
            texto = (await header.inner_text()).strip()
            if texto:
                headers.append(texto)
        return headers

    async def _coletar_parcelas_pagina(self, id_tabela: str, headers: list) -> list:
        parcelas = []
        seletor = Locators.LINHAS_TABELA.format(id=id_tabela)
        for linha in await self.page.locator(seletor).all():
            valores = [await self._texto_celula(coluna) for coluna in await linha.locator("td").all()]
            if len(valores) >= len(headers):
                parcelas.append(dict(zip(headers, valores)))
        return parcelas

    async def _texto_celula(self, coluna) -> str:
        try:
            span = coluna.locator("span").first
            if await span.count():
                return (await span.inner_text(timeout=5000)).strip()
            return (await coluna.inner_text(timeout=5000)).strip()
        except Exception:
            return ""

    async def _ir_para_proxima_pagina(self, id_tabela: str) -> bool:
        try:
            seletor = Locators.BOTAO_PROXIMA_PAGINA.format(id=id_tabela)
            botao = self.page.locator(seletor).first
            if not await botao.count() or not await botao.is_visible():
                return False

            classes = await botao.get_attribute("class") or ""
            if "disabled" in classes:
                return False

            await botao.click()
            await self.aguardar(1.5)
            return True
        except Exception:
            return False
