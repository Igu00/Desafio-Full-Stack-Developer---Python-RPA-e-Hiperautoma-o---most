import unicodedata
from typing import Optional

from robo.portal_transparencia.locators import FILTROS_DISPONIVEIS


def normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def extrair_digitos(valor: str) -> str:
    return "".join(c for c in valor if c.isdigit())


def documento_valido(digitos: str) -> bool:
    return len(digitos) == 11


def formatar_cpf_portal(digitos: str) -> str:
    return f"{digitos[:9]}-{digitos[9:]}"


def resolver_filtro(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None

    if valor.strip().isdigit():
        indice = int(valor.strip()) - 1
        nomes = list(FILTROS_DISPONIVEIS)
        return nomes[indice] if 0 <= indice < len(nomes) else None

    valor_normalizado = normalizar(valor)
    for nome in FILTROS_DISPONIVEIS:
        if normalizar(nome) == valor_normalizado:
            return nome
    return None
