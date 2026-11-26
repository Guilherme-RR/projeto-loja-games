from datetime import datetime
from decimal import Decimal, InvalidOperation

from db import execute_one
from werkzeug.utils import secure_filename

GENEROS = ['Ação', 'Aventura', 'FPS', 'RPG', 'Esportes', 'Corrida', 'Estratégia', 'Luta', 'Simulação', 'Terror', 'Outro']
EXTENSOES_CAPA = ['jpg', 'jpeg', 'png', 'webp']
PRECO_MAXIMO = Decimal('99999999.99')


def so_digitos(texto):
    resultado = ''
    for letra in texto:
        if letra in '0123456789':
            resultado += letra
    return resultado


def converter_preco(texto):
    if texto is None:
        return None

    texto = texto.strip()
    if not texto:
        return None

    # Aceita 1234,56 / 1.234,56 e também 1234.56 para facilitar o campo HTML.
    if ',' not in texto and texto.count('.') == 1:
        try:
            return Decimal(texto)
        except InvalidOperation:
            return None

    partes = texto.split(',')
    if len(partes) > 2:
        return None

    centavos = ''
    if len(partes) == 2:
        centavos = partes[1]
        if len(centavos) == 0 or len(centavos) > 2 or so_digitos(centavos) != centavos:
            return None

    grupos = partes[0].split('.')
    numero = ''
    for posicao in range(len(grupos)):
        grupo = grupos[posicao]
        if grupo == '' or so_digitos(grupo) != grupo:
            return None
        if len(grupos) > 1 and posicao == 0 and len(grupo) > 3:
            return None
        if posicao > 0 and len(grupo) != 3:
            return None
        numero += grupo

    if centavos != '':
        numero += '.' + centavos

    try:
        return Decimal(numero)
    except InvalidOperation:
        return None


def extensao_da_capa(nome_arquivo):
    nome_seguro = secure_filename(nome_arquivo)
    if '.' not in nome_seguro:
        return ''
    return nome_seguro.rsplit('.', 1)[1].lower()


def validar_jogo(dados, capa):
    erros = []

    if not dados['nome']:
        erros.append('Informe o nome do jogo.')
    elif len(dados['nome']) < 2:
        erros.append('O nome deve ter pelo menos 2 caracteres.')
    elif len(dados['nome']) > 255:
        erros.append('O nome deve ter no máximo 255 caracteres.')

    if not dados['genero']:
        erros.append('Selecione um gênero.')
    elif dados['genero'] not in GENEROS:
        erros.append('Selecione um gênero válido.')

    try:
        plataforma_id = int(dados['plataforma_id'])
    except (ValueError, TypeError):
        plataforma_id = 0
    if plataforma_id == 0:
        erros.append('Selecione uma plataforma.')
    else:
        plataforma = execute_one(
            'SELECT id_plataforma FROM plataformas WHERE id_plataforma = %s',
            (plataforma_id,),
        )
        if plataforma is None:
            erros.append('Selecione uma plataforma válida.')

    preco = converter_preco(dados['preco'])
    if preco is None:
        erros.append('Informe um preço válido.')
    elif preco < 0:
        erros.append('O preço não pode ser negativo.')
    elif preco > PRECO_MAXIMO:
        erros.append('O preço informado é maior que o limite aceito.')

    try:
        estoque = int(dados['estoque'])
        if estoque < 0:
            erros.append('O estoque não pode ser negativo.')
    except (ValueError, TypeError):
        erros.append('Informe o estoque com um número inteiro.')

    if dados['data_lancamento']:
        try:
            data = datetime.strptime(dados['data_lancamento'], '%Y-%m-%d')
            if data.year < 1970:
                erros.append('A data de lançamento deve ser a partir de 1970.')
        except ValueError:
            erros.append('Informe uma data de lançamento válida.')

    if capa is not None and extensao_da_capa(capa.filename) not in EXTENSOES_CAPA:
        erros.append('A capa deve ser JPG, JPEG, PNG ou WEBP.')

    return erros
