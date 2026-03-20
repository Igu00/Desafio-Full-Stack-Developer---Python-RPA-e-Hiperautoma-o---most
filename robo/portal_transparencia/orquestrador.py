import json
from datetime import datetime
from log import BaseLogger
from robo.portal_transparencia.web_bot import WebBot


class Orquestrador:

    def __init__(self, termo_busca: str, filtro: str = None, tipo_busca: str = "nome", headless: bool = True):
        self.termo_busca = termo_busca
        self.filtro = filtro
        self.tipo_busca = tipo_busca  # "cpf", "nome" ou "nis"
        self.bot = WebBot(headless=headless)
        self.logger = BaseLogger(tribunal='Portal Transparência')

    async def executar(self) -> dict:
        resultado = self._criar_resultado_base()

        try:
            self.logger.log_info(f"Buscando: {self.termo_busca}")
            await self.bot.iniciar()

            await self.bot.acessar_portal()
            await self.bot.realizar_busca(self.termo_busca, self.filtro)

            encontrou = await self.bot.acessar_primeiro_resultado()
            if not encontrou:
                resultado["status"] = "sem_resultados"
                if self.tipo_busca in ("cpf", "nis"):
                    resultado["mensagem"] = "Não foi possível retornar os dados no tempo de resposta solicitado"
                else:
                    resultado["mensagem"] = f"Foram encontrados 0 resultados para o termo {self.termo_busca}"
                self.logger.log_info("Sem resultados")
                return resultado

            dados_pessoa = await self.bot.coletar_dados_pessoa()
            resultado["pessoa"] = dados_pessoa

            evidencia = await self.bot.capturar_evidencia()
            resultado["evidencia_base64"] = evidencia

            await self.bot.expandir_recebimentos()
            beneficios_resumo = await self.bot.coletar_beneficios_resumo()
            self.logger.log_info(f"{len(beneficios_resumo)} benefício(s) encontrado(s)")

            resultado["beneficios"] = await self._coletar_detalhes_beneficios(beneficios_resumo)

            resultado["status"] = "sucesso"
            resultado["mensagem"] = f"{len(resultado['beneficios'])} benefício(s) processado(s)"
            self.logger.log_info(f"Concluído - {resultado['mensagem']}")

        except Exception as e:
            resultado["status"] = "erro"
            resultado["mensagem"] = str(e)
            self.logger.log_error(f"Falha na execução: {e}")

        finally:
            await self.bot.finalizar()

        return resultado

    async def _coletar_detalhes_beneficios(self, beneficios_resumo: list) -> list:
        dados_beneficios = []
        url_pagina_pessoa = self.bot.page.url

        for beneficio in beneficios_resumo:
            nome = beneficio["tipo_recurso"]
            self.logger.log_info(f"Processando: {nome}")

            beneficio_data = {
                "tipo_recurso": nome,
                "nis": beneficio["nis"],
                "nome_beneficiario": beneficio["nome_beneficiario"],
                "valor_recebido": beneficio["valor_recebido"],
                "parcelas": [],
                "detalhe_base64": ""
            }

            try:
                link = beneficio.get("link_detalhar", "")
                if not link:
                    self.logger.log_warning(f"'{nome}' sem link de detalhe")
                    dados_beneficios.append(beneficio_data)
                    continue

                acessou = await self.bot.acessar_detalhe_beneficio(link)
                if not acessou:
                    dados_beneficios.append(beneficio_data)
                    continue

                detalhe_b64 = await self.bot.capturar_detalhe_beneficio_base64()
                beneficio_data["detalhe_base64"] = detalhe_b64

                parcelas = await self.bot.coletar_parcelas_detalhe()
                beneficio_data["parcelas"] = parcelas

                await self.bot.navegar(url_pagina_pessoa)
                await self.bot.esperar_carregamento()
                await self.bot.aguardar(0.3)

            except Exception as e:
                self.logger.log_error(f"Falha em '{nome}': {e}")

            dados_beneficios.append(beneficio_data)

        return dados_beneficios

    def _criar_resultado_base(self) -> dict:
        return {
            "status": "",
            "mensagem": "",
            "data_execucao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "termo_busca": self.termo_busca,
            "filtro": self.filtro,
            "pessoa": {},
            "evidencia_base64": "",
            "beneficios": []
        }
