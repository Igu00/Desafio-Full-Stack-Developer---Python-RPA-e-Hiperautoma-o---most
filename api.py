import asyncio
import json
import os
import uuid
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator

from robo.portal_transparencia.orquestrador import Orquestrador
from robo.portal_transparencia.locators import FILTROS_DISPONIVEIS
from robo.portal_transparencia.validacao import (
    documento_valido,
    extrair_digitos,
    formatar_cpf_portal,
    resolver_filtro,
)

load_dotenv()

MAX_CONSULTAS_SIMULTANEAS = int(os.getenv("MAX_CONSULTAS_SIMULTANEAS", "3"))
MAX_FILA_CONSULTAS = int(os.getenv("MAX_FILA_CONSULTAS", "10"))
TEMPO_EXPIRACAO_CONSULTA = int(os.getenv("TEMPO_EXPIRACAO_CONSULTA", "3600"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
API_KEY = os.getenv("API_KEY", "")
PASTA_RESULTADOS = "resultados"


def validar_api_key(x_api_key: str = Header(default="")):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API key inválida ou ausente")


class ConsultaRequest(BaseModel):
    cpf: Optional[str] = None
    nome: Optional[str] = None
    nis: Optional[str] = None
    filtro: Optional[str] = None

    @field_validator("cpf")
    @classmethod
    def cpf_valido(cls, v):
        if v is not None and not documento_valido(extrair_digitos(v)):
            raise ValueError("CPF inválido: informe 11 dígitos")
        return v

    @field_validator("nis")
    @classmethod
    def nis_valido(cls, v):
        if v is not None and not documento_valido(extrair_digitos(v)):
            raise ValueError("NIS inválido: informe 11 dígitos")
        return v

    @field_validator("nome")
    @classmethod
    def nome_valido(cls, v):
        if v is not None:
            if not v.strip():
                raise ValueError("Nome não pode ser vazio")
            if len(v.strip()) > 120:
                raise ValueError("Nome muito longo: máximo de 120 caracteres")
        return v


app = FastAPI(
    title="Portal da Transparência - API",
    description="API assíncrona para consulta de Pessoa Física no Portal da Transparência",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

consultas = {}
semaforo = asyncio.Semaphore(MAX_CONSULTAS_SIMULTANEAS)


def limpar_consultas_expiradas():
    agora = datetime.now()
    expiradas = [
        consulta_id
        for consulta_id, dados in consultas.items()
        if dados["status"] != "processando"
        and (agora - dados["criado_em"]).total_seconds() > TEMPO_EXPIRACAO_CONSULTA
    ]
    for consulta_id in expiradas:
        del consultas[consulta_id]


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/filtros")
async def listar_filtros():
    return {
        "filtros": [
            {"id": i + 1, "nome": nome.title()}
            for i, nome in enumerate(FILTROS_DISPONIVEIS)
        ]
    }


@app.post("/consulta", dependencies=[Depends(validar_api_key)])
async def iniciar_consulta(request: ConsultaRequest):
    if not request.cpf and not request.nome and not request.nis:
        raise HTTPException(status_code=400, detail="Informe ao menos um campo: cpf, nome ou nis")

    em_processamento = sum(1 for dados in consultas.values() if dados["status"] == "processando")
    if em_processamento >= MAX_FILA_CONSULTAS:
        raise HTTPException(status_code=429, detail="Limite de consultas em andamento atingido. Tente novamente em instantes.")

    if request.cpf:
        termo_busca = formatar_cpf_portal(extrair_digitos(request.cpf))
        tipo_busca = "cpf"
    elif request.nome:
        termo_busca = request.nome.strip()
        tipo_busca = "nome"
    else:
        termo_busca = extrair_digitos(request.nis)
        tipo_busca = "nis"

    filtro = resolver_filtro(request.filtro)
    if request.filtro and not filtro:
        raise HTTPException(status_code=400, detail=f"Filtro '{request.filtro}' não reconhecido. Consulte GET /filtros")

    limpar_consultas_expiradas()

    consulta_id = uuid.uuid4().hex[:8]
    consultas[consulta_id] = {
        "status": "processando",
        "mensagem": "Raspagem em andamento...",
        "criado_em": datetime.now(),
        "termo_busca": termo_busca,
        "tipo_busca": tipo_busca,
        "filtro": filtro,
        "resultado": None,
        "arquivo_json": None,
    }

    asyncio.create_task(executar_raspagem(consulta_id, termo_busca, filtro, tipo_busca))

    return {
        "consulta_id": consulta_id,
        "status": "processando",
        "mensagem": "Consulta iniciada. Use GET /consulta/{consulta_id} para acompanhar.",
    }


@app.get("/consulta/{consulta_id}", dependencies=[Depends(validar_api_key)])
async def consultar_status(consulta_id: str):
    if consulta_id not in consultas:
        raise HTTPException(status_code=404, detail="Consulta não encontrada")

    dados = consultas[consulta_id]
    return {
        "consulta_id": consulta_id,
        "status": dados["status"],
        "mensagem": dados["mensagem"],
        "data_hora": dados["criado_em"].strftime("%d/%m/%Y %H:%M:%S"),
        "termo_busca": dados["termo_busca"],
        "filtro": dados["filtro"],
        "resultado": dados["resultado"],
        "arquivo_json": dados["arquivo_json"],
    }


async def executar_raspagem(consulta_id: str, termo_busca: str, filtro: str, tipo_busca: str):
    async with semaforo:
        consulta = consultas.get(consulta_id)
        if consulta is None:
            return

        try:
            orquestrador = Orquestrador(
                termo_busca=termo_busca,
                filtro=filtro,
                tipo_busca=tipo_busca,
                headless=HEADLESS,
            )
            resultado = await orquestrador.executar()

            nome_arquivo = f"{consulta_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            os.makedirs(PASTA_RESULTADOS, exist_ok=True)
            with open(os.path.join(PASTA_RESULTADOS, nome_arquivo), "w", encoding="utf-8") as f:
                json.dump(resultado, f, ensure_ascii=False, indent=2)

            consulta.update({
                "status": resultado["status"],
                "mensagem": resultado["mensagem"],
                "resultado": resultado,
                "arquivo_json": nome_arquivo,
            })

        except Exception as e:
            consulta.update({
                "status": "erro",
                "mensagem": str(e) or "Falha inesperada na execução da raspagem",
            })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
