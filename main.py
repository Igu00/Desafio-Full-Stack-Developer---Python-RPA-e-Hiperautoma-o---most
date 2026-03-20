import asyncio
import json
import sys
import argparse
import unicodedata

from robo.portal_transparencia.orquestrador import Orquestrador
from robo.portal_transparencia.locators import FILTROS_DISPONIVEIS


def normalizar(texto: str) -> str:
    """Remove acentos e converte pra minúsculo."""
    nfkd = unicodedata.normalize('NFKD', texto)
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def formatar_cpf_portal(digitos: str) -> str:
    """Formata o CPF no padrão que o portal espera: sem pontos, só o hífen."""
    return f"{digitos[:9]}-{digitos[9:]}"


def validar_cpf(cpf: str) -> bool:
    """Valida um CPF pelos dígitos verificadores."""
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
    """Valida o NIS pelo número de dígitos (11)."""
    if len(nis) != 11 or nis == nis[0] * 11:
        return False
    return True


def resolver_filtro(valor: str) -> str:
    """Tenta resolver o filtro pelo nome (com ou sem acento) ou pelo número."""
    if not valor:
        return None

    filtro_normalizado = normalizar(valor)
    filtros_normalizados = {normalizar(k): k for k in FILTROS_DISPONIVEIS.keys()}

    if filtro_normalizado in filtros_normalizados:
        return filtros_normalizados[filtro_normalizado]

    if valor.isdigit():
        idx = int(valor) - 1
        chaves = list(FILTROS_DISPONIVEIS.keys())
        if 0 <= idx < len(chaves):
            return chaves[idx]

    return None


def parse_args():
    parser = argparse.ArgumentParser(
        description="Portal da Transparência - Consulta Pessoa Física",
        formatter_class=argparse.RawTextHelpFormatter
    )

    grupo_busca = parser.add_mutually_exclusive_group(required=True)
    grupo_busca.add_argument('--cpf', type=str, help='CPF para busca (apenas números, 11 dígitos)')
    grupo_busca.add_argument('--nome', type=str, help='Nome para busca')
    grupo_busca.add_argument('--nis', type=str, help='NIS para busca (apenas números, 11 dígitos)')

    parser.add_argument('--filtro', type=str, help='Filtro de busca (nome ou número)')
    parser.add_argument('--visible', action='store_true', help='Exibir o navegador (desativa headless)')
    parser.add_argument('--output', type=str, default='resultado.json', help='Caminho do arquivo de saída (padrão: resultado.json)')

    return parser.parse_args()


def obter_termo_busca(args) -> tuple:
    """Valida e retorna o termo de busca e o tipo a partir dos argumentos."""
    if args.cpf:
        digitos = ''.join(c for c in args.cpf if c.isdigit())
        if not validar_cpf(digitos):
            print("CPF inválido. Verifique os dígitos e tente novamente.")
            sys.exit(1)
        return formatar_cpf_portal(digitos), "cpf"

    if args.nome:
        if not args.nome.strip():
            print("O nome não pode ser vazio.")
            sys.exit(1)
        return args.nome.strip(), "nome"

    if args.nis:
        digitos = ''.join(c for c in args.nis if c.isdigit())
        if not validar_nis(digitos):
            print("NIS inválido. Verifique os dígitos e tente novamente.")
            sys.exit(1)
        return digitos, "nis"


def main():
    args = parse_args()
    headless = not args.visible

    termo_busca, tipo_busca = obter_termo_busca(args)
    filtro = resolver_filtro(args.filtro) if args.filtro else None

    orquestrador = Orquestrador(
        termo_busca=termo_busca,
        filtro=filtro,
        tipo_busca=tipo_busca,
        headless=headless
    )

    resultado = asyncio.run(orquestrador.executar())

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    print(f"\nStatus: {resultado['status']}")
    print(f"Mensagem: {resultado['mensagem']}")
    print(f"Resultado salvo em {args.output}")


if __name__ == "__main__":
    main()
