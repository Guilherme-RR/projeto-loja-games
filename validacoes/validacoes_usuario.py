from datetime import datetime

from db import execute_one

UFS = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA',
       'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO']


def so_digitos(texto):
    if not texto:
        return ''
    resultado = ''
    for caractere in texto:
        if caractere in '0123456789':
            resultado += caractere
    return resultado


def formatar_celular(celular):
    if not celular:
        return None
    digitos = so_digitos(celular)
    if len(digitos) == 11:
        return f'({digitos[0:2]}) {digitos[2:7]}-{digitos[7:11]}'
    if len(digitos) == 10:
        return f'({digitos[0:2]}) {digitos[2:6]}-{digitos[6:10]}'
    return celular


def formatar_cpf(cpf):
    if not cpf:
        return None
    digitos = so_digitos(cpf)
    if len(digitos) != 11:
        return cpf
    return f'{digitos[0:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:11]}'


def formatar_cep(cep):
    if not cep:
        return None
    digitos = so_digitos(cep)
    if len(digitos) != 8:
        return cep
    return f'{digitos[0:5]}-{digitos[5:8]}'


def calcular_digito_cpf(digitos, quantidade):
    soma = 0
    for posicao in range(quantidade):
        peso = quantidade + 1 - posicao
        soma += int(digitos[posicao]) * peso
    resto = (soma * 10) % 11
    if resto == 10:
        resto = 0
    return resto


def validar_nome(nome):
    if not nome:
        return 'Informe o nome do usuário.'
    if len(nome) < 3:
        return 'O nome deve ter pelo menos 3 caracteres.'
    if len(nome) > 255:
        return 'O nome deve ter no máximo 255 caracteres.'
    return None


def validar_email(email, id_usuario=0):
    mensagem = 'Informe um e-mail válido, por exemplo nome@dominio.com.br.'
    if not email:
        return 'Informe o e-mail.'
    if len(email) > 255:
        return 'O e-mail deve ter no máximo 255 caracteres.'
    if ' ' in email or email.count('@') != 1:
        return mensagem

    antes, depois = email.split('@')
    if antes == '' or '.' not in depois:
        return mensagem
    if depois.startswith('.') or depois.endswith('.'):
        return mensagem

    existente = execute_one(
        'SELECT id_usuario FROM usuarios WHERE email = %s AND id_usuario <> %s',
        (email, id_usuario),
    )
    if existente:
        return 'Já existe um usuário com este e-mail.'
    return None


def validar_senha(senha, confirmacao, id_usuario=0):
    if id_usuario != 0 and not senha and not confirmacao:
        return None
    if len(senha) < 8:
        return 'A senha deve ter pelo menos 8 caracteres.'
    if len(senha) > 128:
        return 'A senha deve ter no máximo 128 caracteres.'

    tem_letra = False
    tem_numero = False
    for caractere in senha:
        if caractere.isalpha():
            tem_letra = True
        if caractere in '0123456789':
            tem_numero = True
    if not tem_letra or not tem_numero:
        return 'A senha deve ter letras e números.'
    if senha != confirmacao:
        return 'A confirmação da senha não confere.'
    return None


def validar_perfil_id(perfil_id):
    try:
        numero = int(perfil_id)
    except (ValueError, TypeError):
        return 'Selecione um perfil.'

    perfil = execute_one('SELECT id_perfil FROM perfis WHERE id_perfil = %s', (numero,))
    if perfil is None:
        return 'Selecione um perfil válido.'
    return None


def validar_celular(celular):
    if not celular:
        return None
    digitos = so_digitos(celular)
    if len(digitos) not in (10, 11):
        return 'Informe o celular com DDD, com 10 ou 11 dígitos.'
    return None


def validar_cpf(cpf, id_usuario=0):
    if not cpf:
        return None

    digitos = so_digitos(cpf)
    if len(digitos) != 11:
        return 'O CPF deve ter 11 dígitos.'
    if digitos == digitos[0] * 11:
        return 'Informe um CPF válido.'
    if calcular_digito_cpf(digitos, 9) != int(digitos[9]):
        return 'Informe um CPF válido.'
    if calcular_digito_cpf(digitos, 10) != int(digitos[10]):
        return 'Informe um CPF válido.'

    existente = execute_one(
        'SELECT id_usuario FROM usuarios WHERE cpf = %s AND id_usuario <> %s',
        (formatar_cpf(cpf), id_usuario),
    )
    if existente:
        return 'Já existe um usuário com este CPF.'
    return None


def validar_data_nascimento(texto):
    if not texto:
        return None
    try:
        data = datetime.strptime(texto, '%Y-%m-%d')
    except ValueError:
        return 'Informe uma data de nascimento válida.'
    if data > datetime.now():
        return 'A data de nascimento não pode estar no futuro.'
    if data.year < 1900:
        return 'A data de nascimento deve ser a partir de 1900.'
    return None


def validar_cep(cep):
    if not cep:
        return None
    if len(so_digitos(cep)) != 8:
        return 'Informe um CEP com 8 dígitos.'
    return None


def validar_estado(estado):
    if not estado:
        return None
    if estado not in UFS:
        return 'Selecione um estado válido.'
    return None


def validar_tamanho(valor, rotulo, maximo):
    if valor and len(valor) > maximo:
        return f'O campo {rotulo} deve ter no máximo {maximo} caracteres.'
    return None


def validar_usuario(dados, id_usuario=0):
    erros = []

    validacoes = [
        validar_nome(dados['nome']),
        validar_email(dados['email'], id_usuario),
        validar_senha(dados['senha'], dados['confirmacao'], id_usuario),
        validar_perfil_id(dados['perfil_id']),
        validar_celular(dados['celular']),
        validar_cpf(dados['cpf'], id_usuario),
        validar_data_nascimento(dados['data_nascimento']),
        validar_cep(dados['cep']),
        validar_tamanho(dados['endereco'], 'endereço', 255),
        validar_tamanho(dados['numero'], 'número', 20),
        validar_tamanho(dados['complemento'], 'complemento', 100),
        validar_tamanho(dados['cidade'], 'cidade', 100),
        validar_estado(dados['estado']),
    ]

    for erro in validacoes:
        if erro:
            erros.append(erro)

    return erros
