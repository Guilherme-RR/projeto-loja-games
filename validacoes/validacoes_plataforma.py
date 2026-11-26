from datetime import datetime

from db import execute_one

TIPOS_PLATAFORMA = ['Console de mesa', 'Console portátil', 'Híbrido', 'PC', 'Mobile']


def validar_plataforma(dados, id_plataforma=0):
    erros = []

    if not dados['nome']:
        erros.append('Informe o nome da plataforma.')
    elif len(dados['nome']) < 2:
        erros.append('O nome da plataforma deve ter pelo menos 2 caracteres.')
    elif len(dados['nome']) > 100:
        erros.append('O nome da plataforma deve ter no máximo 100 caracteres.')
    else:
        existente = execute_one(
            'SELECT id_plataforma FROM plataformas WHERE nome = %s AND id_plataforma <> %s',
            (dados['nome'], id_plataforma),
        )
        if existente:
            erros.append('Já existe uma plataforma com este nome.')

    if not dados['fabricante']:
        erros.append('Informe o fabricante.')
    elif len(dados['fabricante']) > 100:
        erros.append('O fabricante deve ter no máximo 100 caracteres.')

    if dados['tipo'] not in TIPOS_PLATAFORMA:
        erros.append('Selecione um tipo de plataforma válido.')

    if dados['data_lancamento']:
        try:
            data = datetime.strptime(dados['data_lancamento'], '%Y-%m-%d')
            if data.year < 1970:
                erros.append('A data de lançamento deve ser a partir de 1970.')
        except ValueError:
            erros.append('Informe uma data de lançamento válida.')

    return erros
