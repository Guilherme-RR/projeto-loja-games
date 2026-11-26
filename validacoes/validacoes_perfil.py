from db import execute_one


def validar_nome(nome, id_perfil=0):
    if not nome:
        return 'Informe o nome do perfil.'
    if len(nome) < 3:
        return 'O nome deve ter pelo menos 3 caracteres.'
    if len(nome) > 100:
        return 'O nome deve ter no máximo 100 caracteres.'

    existente = execute_one(
        'SELECT id_perfil FROM perfis WHERE nome = %s AND id_perfil <> %s',
        (nome, id_perfil),
    )
    if existente:
        return 'Já existe um perfil com este nome.'
    return None


def validar_descricao(descricao):
    if descricao and len(descricao) > 255:
        return 'A descrição deve ter no máximo 255 caracteres.'
    return None


def validar_perfil(nome, descricao, id_perfil=0):
    erros = []

    erro = validar_nome(nome, id_perfil)
    if erro:
        erros.append(erro)

    erro = validar_descricao(descricao)
    if erro:
        erros.append(erro)

    return erros
