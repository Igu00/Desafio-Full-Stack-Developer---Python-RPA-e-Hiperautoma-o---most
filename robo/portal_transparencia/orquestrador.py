from datetime import datetime

from log import obter_logger
from robo.portal_transparencia.web_bot import WebBot

MENSAGEM_ERRO_DOCUMENTO = "Não foi possível retornar os dados no tempo de resposta solicitado"


class Orquestrador:

    def __init__(self, termo_busca: str, filtro: str = None, tipo_busca: str = "nome", headless: bool = True):
        self.termo_busca = termo_busca
        self.filtro = filtro
        self.tipo_busca = tipo_busca
        self.bot = WebBot(headless=headless)
        self.logger = obter_logger("orquestrador")

    async def executar(self) -> dict:
        resultado = self._criar_resultado_base()

        try:
            self.logger.info(f"Iniciando busca por: {self.termo_busca}")
            await self.bot.iniciar()
            await self.bot.acessar_portal()
            await self.bot.realizar_busca(self.termo_busca, self.filtro)

            encontrou = await self.bot.acessar_primeiro_resultado()
            if not encontrou:
                resultado["status"] = "sem_resultados"
                resultado["mensagem"] = self._mensagem_sem_resultados()
                self.logger.info("Busca finalizada sem resultados")
                return resultado

            resultado["pessoa"] = await self.bot.coletar_dados_pessoa()
            resultado["evidencia_base64"] = await self.bot.capturar_evidencia()

            await self.bot.expandir_recebimentos()
            beneficios_resumo = await self.bot.coletar_beneficios_resumo()
            self.logger.info(f"{len(beneficios_resumo)} benefício(s) encontrado(s)")

            resultado["beneficios"] = await self._coletar_detalhes_beneficios(beneficios_resumo)
            resultado["status"] = "sucesso"
            resultado["mensagem"] = f"{len(resultado['beneficios'])} benefício(s) processado(s)"
            self.logger.info(f"Execução concluída - {resultado['mensagem']}")

        except Exception as e:
            resultado["status"] = "erro"
            resultado["mensagem"] = str(e)
            self.logger.error(f"Falha na execução: {e}")

        finally:
            await self.bot.finalizar()

        return resultado

    async def _coletar_detalhes_beneficios(self, beneficios_resumo: list) -> list:
        beneficios = []

        for resumo in beneficios_resumo:
            beneficio = {
                "tipo_recurso": resumo["tipo_recurso"],
                "nis": resumo["nis"],
                "nome_beneficiario": resumo["nome_beneficiario"],
                "valor_recebido": resumo["valor_recebido"],
                "parcelas": [],
                "detalhe_base64": "",
            }
            self.logger.info(f"Processando benefício: {beneficio['tipo_recurso']}")

            try:
                acessou = await self.bot.acessar_detalhe_beneficio(resumo["link_detalhar"])
                if acessou:
                    beneficio["detalhe_base64"] = await self.bot.capturar_detalhe_beneficio_base64()
                    beneficio["parcelas"] = await self.bot.coletar_parcelas_detalhe()
                else:
                    self.logger.warning(f"Benefício '{beneficio['tipo_recurso']}' sem link de detalhe")
            except Exception as e:
                self.logger.error(f"Falha ao detalhar '{beneficio['tipo_recurso']}': {e}")

            beneficios.append(beneficio)

        return beneficios

    def _mensagem_sem_resultados(self) -> str:
        if self.tipo_busca in ("cpf", "nis"):
            return MENSAGEM_ERRO_DOCUMENTO
        return f"Foram encontrados 0 resultados para o termo {self.termo_busca}"

    def _criar_resultado_base(self) -> dict:
        return {
            "status": "",
            "mensagem": "",
            "data_execucao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "termo_busca": self.termo_busca,
            "filtro": self.filtro,
            "pessoa": {},
            "evidencia_base64": "",
            "beneficios": [],
        }
