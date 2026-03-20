import asyncio
from base.playwright_base import PlaywrightBase
from log import BaseLogger
from robo.portal_transparencia.locators import Locators, FILTROS_DISPONIVEIS


URL_PORTAL = "https://portaldatransparencia.gov.br/pessoa/visao-geral"


class WebBot(PlaywrightBase):

    def __init__(self, headless=True):
        super().__init__(Locators(), headless=headless)
        self.logger = BaseLogger(tribunal='Portal Transparência')

    async def iniciar(self):
        await self.iniciar_context()

    async def finalizar(self):
        await self.fechar_browser()

    async def fechar_cookie_bar(self):
        try:
            await self.page.evaluate('''
                document.querySelector("#footer-brasil")?.remove();
                document.querySelector(".cookiebar")?.remove();
                document.querySelector("#cookiebar")?.remove();
            ''')
        except Exception:
            pass

    async def verificar_captcha(self):
        tem_captcha = await self.verifica_existencia_elemento(Locators.BOTAO_CAPTCHA, timeout=3000)
        if tem_captcha:
            raise Exception("Captcha detectado - não é possível continuar automaticamente.")

    async def acessar_portal(self):
        await self.navegar(URL_PORTAL)
        await self.esperar_carregamento()
        await self.aguardar(1)

        await self.fechar_cookie_bar()

        try:
            await self.clicar_elemento_force(Locators.BOTAO_ACESSAR_BUSCA)
        except Exception:
            self.logger.log_warning("Clique normal falhou, tentando via JS")
            await self.clicar_elemento_js(Locators.BOTAO_ACESSAR_BUSCA)
        await self.esperar_carregamento()

    async def realizar_busca(self, termo_busca: str, filtro: str = None):
        await self.fechar_cookie_bar()
        await self.esperar_elemento(Locators.INPUT_BUSCA)
        await self.digitar_elemento(Locators.INPUT_BUSCA, termo_busca)

        if filtro:
            await self._aplicar_filtro(filtro)

        await self.clicar_elemento_js(Locators.BOTAO_CONSULTAR)
        await self.esperar_carregamento()

        await self.verifica_existencia_elemento(Locators.CONTAINER_RESULTADOS, timeout=20000)
        await self.aguardar(1)

    async def _aplicar_filtro(self, filtro: str):
        filtro_normalizado = filtro.strip().lower()
        seletor_label = FILTROS_DISPONIVEIS.get(filtro_normalizado)

        if not seletor_label:
            self.logger.log_warning(f"Filtro '{filtro}' não reconhecido")
            return

        await self.clicar_elemento_js(Locators.BOTAO_EXPANDIR_FILTROS)
        await self.aguardar(1)

        await self.clicar_elemento_js(seletor_label)
        await self.aguardar(0.5)
        self.logger.log_info(f"Filtro aplicado: {filtro}")

    async def acessar_primeiro_resultado(self):
        await self.fechar_cookie_bar()

        existe = await self.verifica_existencia_elemento(Locators.LINK_PRIMEIRO_RESULTADO, timeout=10000)
        if not existe:
            self.logger.log_warning("Nenhum resultado encontrado")
            return False

        try:
            await self.clicar_elemento_force(Locators.LINK_PRIMEIRO_RESULTADO)
        except Exception:
            await self.clicar_elemento_js(Locators.LINK_PRIMEIRO_RESULTADO)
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
                self.logger.log_warning(f"Campo '{chave}' não encontrado")

        return dados

    async def capturar_evidencia(self) -> str:
        return await self.capturar_screenshot_base64()

    async def expandir_recebimentos(self):
        await self.fechar_cookie_bar()

        existe = await self.verifica_existencia_elemento(Locators.BOTAO_EXPANDIR_RECEBIMENTOS, timeout=8000)
        if not existe:
            self.logger.log_warning("Seção de recebimentos não encontrada")
            return False

        try:
            await self.clicar_elemento_force(Locators.BOTAO_EXPANDIR_RECEBIMENTOS)
        except Exception:
            await self.clicar_elemento_js(Locators.BOTAO_EXPANDIR_RECEBIMENTOS)
        await self.aguardar(1)
        return True

    async def coletar_beneficios_resumo(self) -> list:
        beneficios = []

        try:
            existe = await self.verifica_existencia_elemento(Locators.BLOCOS_BENEFICIO, timeout=8000)
            if not existe:
                self.logger.log_info("Nenhum benefício encontrado")
                return beneficios

            blocos = await self.page.locator(Locators.BLOCOS_BENEFICIO).all()

            for bloco in blocos:
                try:
                    responsivo = bloco.locator('div.responsive')
                    nome = (await responsivo.locator('strong').first.inner_text()).strip()
                    linhas = await responsivo.locator('tbody tr').all()

                    for linha in linhas:
                        colunas = await linha.locator('td').all()
                        nis = ""
                        nome_beneficiario = ""
                        valor_recebido = ""
                        link_detalhar = ""

                        try:
                            link_el = colunas[0].locator('a.br-button')
                            link_detalhar = await link_el.get_attribute('href') or ""
                        except Exception:
                            pass

                        try:
                            nis = (await colunas[1].inner_text()).strip()
                        except Exception:
                            pass

                        try:
                            nome_beneficiario = (await colunas[2].inner_text()).strip()
                        except Exception:
                            pass

                        try:
                            valor_recebido = (await colunas[3].inner_text()).strip()
                        except Exception:
                            pass

                        beneficios.append({
                            "tipo_recurso": nome,
                            "nis": nis,
                            "nome_beneficiario": nome_beneficiario,
                            "valor_recebido": valor_recebido,
                            "link_detalhar": link_detalhar
                        })

                except Exception as e:
                    self.logger.log_error(f"Erro ao ler bloco de benefício: {e}")

        except Exception as e:
            self.logger.log_error(f"Erro ao coletar benefícios: {e}")

        return beneficios

    async def acessar_detalhe_beneficio(self, link: str):
        if not link:
            return False

        url_base = "https://portaldatransparencia.gov.br"
        url_completa = link if link.startswith('http') else f"{url_base}{link}"

        await self.navegar(url_completa)
        await self.esperar_carregamento()
        await self.aguardar(0.5)

        await self.fechar_cookie_bar()
        await self.verificar_captcha()

        return True

    async def capturar_detalhe_beneficio_base64(self) -> str:
        import base64
        existe = await self.verifica_existencia_elemento(Locators.ACCORDION_DETALHE, timeout=10000)
        if not existe:
            self.logger.log_warning("Detalhe do benefício não encontrado")
            return ""

        elemento = self.page.locator(Locators.ACCORDION_DETALHE)
        screenshot_bytes = await elemento.screenshot()
        return base64.b64encode(screenshot_bytes).decode('utf-8')

    async def coletar_parcelas_detalhe(self) -> list:
        parcelas = []

        try:
            existe = await self.verifica_existencia_elemento(Locators.TABELA_DETALHE, timeout=10000)
            if not existe:
                return parcelas

            # Exibe todas as linhas de uma vez (sem paginação)
            try:
                tem_btn = await self.verifica_existencia_elemento(Locators.BOTAO_PAGINACAO_COMPLETA, timeout=3000)
                if tem_btn:
                    await self.clicar_elemento(Locators.BOTAO_PAGINACAO_COMPLETA)
                    await self.aguardar(2)
            except Exception:
                pass

            headers_els = await self.page.locator(Locators.HEADERS_DETALHE).all()
            headers = []
            for h in headers_els:
                texto = (await h.inner_text()).strip()
                if texto:
                    headers.append(texto)

            linhas = await self.page.locator(Locators.LINHAS_DETALHE).all()
            for linha in linhas:
                colunas = await linha.locator('td').all()
                valores = []
                for col in colunas:
                    span = col.locator('span').first
                    try:
                        texto = (await span.inner_text()).strip()
                    except Exception:
                        texto = (await col.inner_text()).strip()
                    valores.append(texto)

                if len(valores) >= len(headers):
                    registro = dict(zip(headers, valores))
                    parcelas.append(registro)

        except Exception as e:
            self.logger.log_error(f"Erro ao coletar parcelas: {e}")

        return parcelas

    async def voltar_pagina(self):
        await self.page.go_back()
        await self.esperar_carregamento()
        await self.aguardar(1)
