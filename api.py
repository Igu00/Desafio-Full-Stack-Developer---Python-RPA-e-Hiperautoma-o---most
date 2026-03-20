import asyncio
import json
import os
import uuid
import unicodedata
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from typing import Optional

from robo.portal_transparencia.orquestrador import Orquestrador
from robo.portal_transparencia.locators import FILTROS_DISPONIVEIS


# Configurações via variáveis de ambiente
MAX_CONSULTAS_SIMULTANEAS = int(os.getenv("MAX_CONSULTAS_SIMULTANEAS", "3"))
TEMPO_EXPIRACAO_CONSULTA = int(os.getenv("TEMPO_EXPIRACAO_CONSULTA", "3600"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"


def normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize('NFKD', texto)
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def formatar_cpf_portal(digitos: str) -> str:
    return f"{digitos[:9]}-{digitos[9:]}"


def validar_cpf(cpf: str) -> bool:
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    resto = soma % 11
    if int(cpf[9]) != (0 if resto < 2 else 11 - resto):
        return False
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    resto = soma % 11
    if int(cpf[10]) != (0 if resto < 2 else 11 - resto):
        return False
    return True


def validar_nis(nis: str) -> bool:
    if len(nis) != 11 or nis == nis[0] * 11:
        return False
    return True


def resolver_filtro(valor: str) -> Optional[str]:
    if not valor:
        return None
    filtro_normalizado = normalizar(valor)
    filtros_normalizados = {normalizar(k): k for k in FILTROS_DISPONIVEIS.keys()}
    if filtro_normalizado in filtros_normalizados:
        return filtros_normalizados[filtro_normalizado]
    return None


class ConsultaRequest(BaseModel):
    cpf: Optional[str] = None
    nome: Optional[str] = None
    nis: Optional[str] = None
    filtro: Optional[str] = None

    @field_validator('cpf')
    @classmethod
    def cpf_valido(cls, v):
        if v is not None:
            digitos = ''.join(c for c in v if c.isdigit())
            if not validar_cpf(digitos):
                raise ValueError('CPF inválido')
        return v

    @field_validator('nis')
    @classmethod
    def nis_valido(cls, v):
        if v is not None:
            digitos = ''.join(c for c in v if c.isdigit())
            if not validar_nis(digitos):
                raise ValueError('NIS inválido - deve conter 11 dígitos')
        return v


# Registro de consultas em memória (limpo automaticamente após 1h)
consultas = {}


def _limpar_consultas_antigas(max_idade_segundos: int = None):
    if max_idade_segundos is None:
        max_idade_segundos = TEMPO_EXPIRACAO_CONSULTA
    agora = datetime.now()
    ids_para_remover = []
    for cid, dados in consultas.items():
        try:
            dt = datetime.strptime(dados["data_hora"], "%d/%m/%Y %H:%M:%S")
            if (agora - dt).total_seconds() > max_idade_segundos:
                ids_para_remover.append(cid)
        except Exception:
            pass
    for cid in ids_para_remover:
        del consultas[cid]


app = FastAPI(
    title="Portal da Transparência - API",
    description="API assíncrona para consulta no Portal da Transparência",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Semáforo para limitar raspagens simultâneas
_semaforo = asyncio.Semaphore(MAX_CONSULTAS_SIMULTANEAS)


@app.exception_handler(Exception)
async def tratamento_erro_global(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor"}
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/filtros")
async def listar_filtros():
    return {
        "filtros": [
            {"id": i + 1, "nome": nome.title()}
            for i, nome in enumerate(FILTROS_DISPONIVEIS.keys())
        ]
    }


@app.post("/consulta")
async def iniciar_consulta(request: ConsultaRequest):

    if not request.cpf and not request.nome and not request.nis:
        raise HTTPException(
            status_code=400,
            detail="Informe ao menos um campo: cpf, nome ou nis"
        )

    if request.cpf:
        digitos = ''.join(c for c in request.cpf if c.isdigit())
        termo_busca = formatar_cpf_portal(digitos)
        tipo_busca = "cpf"
    elif request.nome:
        termo_busca = request.nome.strip()
        tipo_busca = "nome"
    else:
        digitos = ''.join(c for c in request.nis if c.isdigit())
        termo_busca = digitos
        tipo_busca = "nis"

    filtro = resolver_filtro(request.filtro) if request.filtro else None
    consulta_id = str(uuid.uuid4())[:8]

    _limpar_consultas_antigas()

    consultas[consulta_id] = {
        "status": "processando",
        "mensagem": "Raspagem em andamento...",
        "data_hora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "termo_busca": termo_busca,
        "tipo_busca": tipo_busca,
        "filtro": filtro,
        "resultado": None,
        "arquivo_json": None
    }

    asyncio.create_task(_executar_raspagem(consulta_id, termo_busca, filtro, tipo_busca))

    return {
        "consulta_id": consulta_id,
        "status": "processando",
        "mensagem": "Consulta iniciada. Use GET /consulta/{consulta_id} para acompanhar."
    }


@app.get("/consulta/{consulta_id}")
async def consultar_status(consulta_id: str):

    if consulta_id not in consultas:
        raise HTTPException(status_code=404, detail="Consulta não encontrada")

    dados = consultas[consulta_id]

    return {
        "consulta_id": consulta_id,
        "status": dados["status"],
        "mensagem": dados["mensagem"],
        "data_hora": dados["data_hora"],
        "termo_busca": dados["termo_busca"],
        "filtro": dados["filtro"],
        "resultado": dados["resultado"] if dados["status"] != "processando" else None,
        "arquivo_json": dados["arquivo_json"]
    }


async def _executar_raspagem(consulta_id: str, termo_busca: str, filtro: str, tipo_busca: str):
    async with _semaforo:
        try:
            orquestrador = Orquestrador(
                termo_busca=termo_busca,
                filtro=filtro,
                tipo_busca=tipo_busca,
                headless=HEADLESS
            )

            resultado = await orquestrador.executar()

            data_hora = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_arquivo = f"{consulta_id}_{data_hora}.json"
            os.makedirs("resultados", exist_ok=True)

            with open(f"resultados/{nome_arquivo}", "w", encoding="utf-8") as f:
                json.dump(resultado, f, ensure_ascii=False, indent=2)

            consultas[consulta_id].update({
                "status": resultado.get("status", "erro"),
                "mensagem": resultado.get("mensagem", ""),
                "resultado": resultado,
                "arquivo_json": nome_arquivo
            })

        except Exception as e:
            consultas[consulta_id].update({
                "status": "erro",
                "mensagem": str(e),
                "resultado": None,
                "arquivo_json": None
            })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
