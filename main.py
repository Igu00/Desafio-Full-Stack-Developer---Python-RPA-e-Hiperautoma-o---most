import argparse
import asyncio
import json
import sys

from robo.portal_transparencia.orquestrador import Orquestrador
from robo.portal_transparencia.validacao import (
    documento_valido,
    extrair_digitos,
    formatar_cpf_portal,
    resolver_filtro,
)


def parse_args():
    parser = argparse.ArgumentParser(description="Portal da Transparência - Consulta Pessoa Física")

    grupo_busca = parser.add_mutually_exclusive_group(required=True)
    grupo_busca.add_argument("--cpf", type=str, help="CPF para busca (11 dígitos)")
    grupo_busca.add_argument("--nome", type=str, help="Nome para busca")
    grupo_busca.add_argument("--nis", type=str, help="NIS para busca (11 dígitos)")

    parser.add_argument("--filtro", type=str, help="Filtro de busca (nome ou número)")
    parser.add_argument("--visible", action="store_true", help="Exibir o navegador (desativa headless)")
    parser.add_argument("--output", type=str, default="resultado.json", help="Arquivo de saída (padrão: resultado.json)")

    return parser.parse_args()


def obter_termo_busca(args) -> tuple:
    if args.cpf is not None:
        digitos = extrair_digitos(args.cpf)
        if not documento_valido(digitos):
            sys.exit("CPF inválido: informe 11 dígitos.")
        return formatar_cpf_portal(digitos), "cpf"

    if args.nome is not None:
        if not args.nome.strip():
            sys.exit("O nome não pode ser vazio.")
        return args.nome.strip(), "nome"

    digitos = extrair_digitos(args.nis)
    if not documento_valido(digitos):
        sys.exit("NIS inválido: informe 11 dígitos.")
    return digitos, "nis"


def main():
    args = parse_args()
    termo_busca, tipo_busca = obter_termo_busca(args)

    filtro = resolver_filtro(args.filtro)
    if args.filtro and not filtro:
        sys.exit(f"Filtro '{args.filtro}' não reconhecido. Consulte os filtros disponíveis no README.")

    orquestrador = Orquestrador(
        termo_busca=termo_busca,
        filtro=filtro,
        tipo_busca=tipo_busca,
        headless=not args.visible,
    )
    resultado = asyncio.run(orquestrador.executar())

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    print(f"\nStatus: {resultado['status']}")
    print(f"Mensagem: {resultado['mensagem']}")
    print(f"Resultado salvo em {args.output}")


if __name__ == "__main__":
    main()
