import os
import uuid

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute_insert, execute_one, execute_query
from validacoes.validacoes_jogo import GENEROS, converter_preco, extensao_da_capa, validar_jogo
from validacoes.validacoes_perfil import validar_perfil
from validacoes.validacoes_plataforma import TIPOS_PLATAFORMA, validar_plataforma
from validacoes.validacoes_usuario import UFS, formatar_cep, formatar_celular, formatar_cpf, validar_usuario

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')

# Liga a proteção CSRF: todo formulário POST do sistema precisa do token.
CSRFProtect(app)

# As capas dos jogos ficam em static/uploads. Pedidos maiores que 2 MB são recusados.
PASTA_UPLOADS = os.path.join(app.root_path, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024
os.makedirs(PASTA_UPLOADS, exist_ok=True)

# As colunas que as telas de usuário leem. A senha fica de fora de propósito.
SELECT_USUARIO = (
    'SELECT u.id_usuario, u.nome, u.email, u.celular, u.data_nascimento, u.cpf, '
    'u.perfil_id, p.nome AS perfil, u.cep, u.endereco, u.numero, u.complemento, '
    'u.cidade, u.estado, u.criado_em, u.atualizado_em '
    'FROM usuarios u '
    'JOIN perfis p ON p.id_perfil = u.perfil_id'
)

# Jogos são o recurso equivalente aos produtos do material, adaptado à Loja Games.
SELECT_JOGO = (
    'SELECT j.id_jogo, j.nome, j.genero, j.plataforma_id, p.nome AS plataforma, '
    'j.preco, j.estoque, j.data_lancamento, j.capa, j.ativo, j.criado_em, j.atualizado_em '
    'FROM jogos j '
    'JOIN plataformas p ON p.id_plataforma = j.plataforma_id'
)

LIMITE_ESTOQUE_BAIXO = 5


# ==============================================================================
# FILTROS DO JINJA
# ==============================================================================

@app.template_filter('data_br')
def data_br(valor):
    if not valor:
        return '—'
    return valor.strftime('%d/%m/%Y')


@app.template_filter('data_hora_br')
def data_hora_br(valor):
    if not valor:
        return '—'
    return valor.strftime('%d/%m/%Y às %H:%M')


@app.template_filter('cpf_oculto')
def cpf_oculto(valor):
    if not valor:
        return '—'
    if len(valor) == 14:
        return '***' + valor[3:11] + '**'
    return valor


def formatar_numero(valor):
    if valor is None:
        valor = 0
    texto = f'{valor:,.2f}'
    return texto.replace(',', 'X').replace('.', ',').replace('X', '.')


@app.template_filter('moeda')
def moeda(valor):
    return 'R$ ' + formatar_numero(valor)


@app.template_filter('mes_br')
def mes_br(valor):
    if not valor:
        return '—'
    partes = valor.split('-')
    if len(partes) == 2:
        return partes[1] + '/' + partes[0]
    return valor


# ==============================================================================
# FUNÇÕES DE APOIO PARA CAPAS
# ==============================================================================

def salvar_capa(capa):
    nome_arquivo = uuid.uuid4().hex + '.' + extensao_da_capa(capa.filename)
    capa.save(os.path.join(PASTA_UPLOADS, nome_arquivo))
    return 'uploads/' + nome_arquivo


def apagar_capa(caminho):
    if caminho is None:
        return

    arquivo = os.path.join(app.root_path, 'static', caminho)
    if os.path.exists(arquivo):
        os.remove(arquivo)


# ==============================================================================
# PÁGINAS PRINCIPAIS / LOGIN
# ==============================================================================

@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'id_usuario' in session:
        return redirect(url_for('dashboard'))

    email = ''

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        senha = request.form.get('senha', '')

        usuario = execute_one(
            'SELECT u.id_usuario, u.nome, u.senha, p.nome AS perfil '
            'FROM usuarios u '
            'JOIN perfis p ON p.id_perfil = u.perfil_id '
            'WHERE u.email = %s',
            (email,),
        )

        if usuario is not None and check_password_hash(usuario['senha'], senha):
            session.clear()
            session['id_usuario'] = usuario['id_usuario']
            session['nome'] = usuario['nome']
            session['perfil'] = usuario['perfil']
            flash(f'Você entrou como {usuario["nome"]}.', 'success')
            return redirect(url_for('dashboard'))

        flash('E-mail ou senha incorretos.', 'danger')

    return render_template('login.html', email=email)


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash('Você saiu do sistema.', 'success')
    return redirect(url_for('login'))


@app.route('/dashboard')
def dashboard():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    perfis = execute_one('SELECT COUNT(*) AS total FROM perfis')
    usuarios = execute_one('SELECT COUNT(*) AS total FROM usuarios')
    jogos = execute_one('SELECT COUNT(*) AS total FROM jogos')
    plataformas = execute_one('SELECT COUNT(*) AS total FROM plataformas')

    return render_template(
        'dashboard.html',
        titulo='Dashboard Loja Games',
        total_perfis=perfis['total'],
        total_usuarios=usuarios['total'],
        total_jogos=jogos['total'],
        total_plataformas=plataformas['total'],
    )


# ==============================================================================
# PERFIS
# ==============================================================================

@app.route('/perfis')
def listar_perfis():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    perfis = execute_query(
        'SELECT id_perfil, nome, descricao, criado_em FROM perfis ORDER BY nome',
        fetch=True,
    )
    return render_template('perfis/perfis-listar.html', titulo='Perfis', perfis=perfis)


@app.route('/perfis/inserir', methods=['GET', 'POST'])
def inserir_perfil():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    nome = ''
    descricao = ''

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        descricao = request.form.get('descricao', '').strip() or None

        erros = validar_perfil(nome, descricao)

        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                novo_id = execute_insert(
                    'INSERT INTO perfis (nome, descricao) VALUES (%s, %s)',
                    (nome, descricao),
                )
                flash(f'Perfil "{nome}" cadastrado (código {novo_id}).', 'success')
                return redirect(url_for('listar_perfis'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um perfil com este nome.', 'danger')
                else:
                    raise

    return render_template(
        'perfis/perfil-form.html',
        acao='criar',
        id_perfil=None,
        nome=nome,
        descricao=descricao,
    )


@app.route('/perfis/<int:id_perfil>/editar', methods=['GET', 'POST'])
def editar_perfil(id_perfil):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    perfil = execute_one(
        'SELECT id_perfil, nome, descricao FROM perfis WHERE id_perfil = %s',
        (id_perfil,),
    )
    if perfil is None:
        abort(404)

    nome = perfil['nome']
    descricao = perfil['descricao']

    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        descricao = request.form.get('descricao', '').strip() or None

        erros = validar_perfil(nome, descricao, id_perfil)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                execute_query(
                    'UPDATE perfis SET nome = %s, descricao = %s WHERE id_perfil = %s',
                    (nome, descricao, id_perfil),
                )
                flash(f'Perfil "{nome}" atualizado.', 'success')
                return redirect(url_for('listar_perfis'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um perfil com este nome.', 'danger')
                else:
                    raise

    return render_template(
        'perfis/perfil-form.html',
        acao='editar',
        id_perfil=id_perfil,
        nome=nome,
        descricao=descricao,
    )


@app.route('/perfis/<int:id_perfil>/excluir', methods=['POST'])
def excluir_perfil(id_perfil):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    perfil = execute_one(
        'SELECT id_perfil, nome FROM perfis WHERE id_perfil = %s',
        (id_perfil,),
    )
    if perfil is None:
        abort(404)

    usuarios = execute_one(
        'SELECT COUNT(*) AS total FROM usuarios WHERE perfil_id = %s',
        (id_perfil,),
    )
    if usuarios['total'] > 0:
        flash(
            f'O perfil "{perfil["nome"]}" tem {usuarios["total"]} usuário(s) e não pode ser excluído.',
            'danger',
        )
        return redirect(url_for('listar_perfis'))

    try:
        execute_query('DELETE FROM perfis WHERE id_perfil = %s', (id_perfil,))
        flash(f'Perfil "{perfil["nome"]}" excluído.', 'success')
    except Error as erro:
        if erro.errno == 1451:
            flash(f'O perfil "{perfil["nome"]}" está em uso e não pode ser excluído.', 'danger')
        else:
            raise

    return redirect(url_for('listar_perfis'))


# ==============================================================================
# USUÁRIOS
# ==============================================================================

@app.route('/usuarios')
def listar_usuarios():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    usuarios = execute_query(SELECT_USUARIO + ' ORDER BY u.nome', fetch=True)
    return render_template('usuarios/lista-users.html', titulo='Usuários', usuarios=usuarios)


@app.route('/usuarios/inserir', methods=['GET', 'POST'])
def inserir_usuario():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    dados = {}

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'email': request.form.get('email', '').strip().lower(),
            'senha': request.form.get('senha', ''),
            'confirmacao': request.form.get('confirmacao', ''),
            'perfil_id': request.form.get('perfil_id', ''),
            'celular': request.form.get('celular', '').strip() or None,
            'data_nascimento': request.form.get('data_nascimento', '').strip() or None,
            'cpf': request.form.get('cpf', '').strip() or None,
            'cep': request.form.get('cep', '').strip() or None,
            'endereco': request.form.get('endereco', '').strip() or None,
            'numero': request.form.get('numero', '').strip() or None,
            'complemento': request.form.get('complemento', '').strip() or None,
            'cidade': request.form.get('cidade', '').strip() or None,
            'estado': request.form.get('estado', '') or None,
        }

        erros = validar_usuario(dados)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                novo_id = execute_insert(
                    'INSERT INTO usuarios (nome, email, senha, celular, data_nascimento, cpf, perfil_id, '
                    'cep, endereco, numero, complemento, cidade, estado) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
                    (
                        dados['nome'],
                        dados['email'],
                        generate_password_hash(dados['senha']),
                        formatar_celular(dados['celular']),
                        dados['data_nascimento'],
                        formatar_cpf(dados['cpf']),
                        dados['perfil_id'],
                        formatar_cep(dados['cep']),
                        dados['endereco'],
                        dados['numero'],
                        dados['complemento'],
                        dados['cidade'],
                        dados['estado'],
                    ),
                )
                flash(f'Usuário "{dados["nome"]}" cadastrado (código {novo_id}).', 'success')
                return redirect(url_for('listar_usuarios'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um usuário com este e-mail ou este CPF.', 'danger')
                else:
                    raise

    perfis = execute_query('SELECT id_perfil, nome FROM perfis ORDER BY nome', fetch=True)
    return render_template(
        'usuarios/cadastro-users.html',
        acao='criar',
        id_usuario=None,
        dados=dados,
        perfis=perfis,
        ufs=UFS,
    )


@app.route('/usuarios/<int:id_usuario>')
def detalhar_usuario(id_usuario):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    usuario = execute_one(SELECT_USUARIO + ' WHERE u.id_usuario = %s', (id_usuario,))
    if usuario is None:
        abort(404)

    return render_template('usuarios/usuario-detalhe.html', usuario=usuario)


@app.route('/usuarios/<int:id_usuario>/editar', methods=['GET', 'POST'])
def editar_usuario(id_usuario):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    usuario = execute_one(SELECT_USUARIO + ' WHERE u.id_usuario = %s', (id_usuario,))
    if usuario is None:
        abort(404)

    dados = usuario

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'email': request.form.get('email', '').strip().lower(),
            'senha': request.form.get('senha', ''),
            'confirmacao': request.form.get('confirmacao', ''),
            'perfil_id': request.form.get('perfil_id', ''),
            'celular': request.form.get('celular', '').strip() or None,
            'data_nascimento': request.form.get('data_nascimento', '').strip() or None,
            'cpf': request.form.get('cpf', '').strip() or None,
            'cep': request.form.get('cep', '').strip() or None,
            'endereco': request.form.get('endereco', '').strip() or None,
            'numero': request.form.get('numero', '').strip() or None,
            'complemento': request.form.get('complemento', '').strip() or None,
            'cidade': request.form.get('cidade', '').strip() or None,
            'estado': request.form.get('estado', '') or None,
        }

        erros = validar_usuario(dados, id_usuario)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                sql = (
                    'UPDATE usuarios SET nome = %s, email = %s, celular = %s, data_nascimento = %s, '
                    'cpf = %s, perfil_id = %s, cep = %s, endereco = %s, numero = %s, complemento = %s, '
                    'cidade = %s, estado = %s'
                )
                params = [
                    dados['nome'],
                    dados['email'],
                    formatar_celular(dados['celular']),
                    dados['data_nascimento'],
                    formatar_cpf(dados['cpf']),
                    dados['perfil_id'],
                    formatar_cep(dados['cep']),
                    dados['endereco'],
                    dados['numero'],
                    dados['complemento'],
                    dados['cidade'],
                    dados['estado'],
                ]

                if dados['senha']:
                    sql += ', senha = %s'
                    params.append(generate_password_hash(dados['senha']))

                sql += ' WHERE id_usuario = %s'
                params.append(id_usuario)

                execute_query(sql, tuple(params))
                flash(f'Usuário "{dados["nome"]}" atualizado.', 'success')
                return redirect(url_for('listar_usuarios'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe um usuário com este e-mail ou este CPF.', 'danger')
                else:
                    raise

    perfis = execute_query('SELECT id_perfil, nome FROM perfis ORDER BY nome', fetch=True)
    return render_template(
        'usuarios/cadastro-users.html',
        acao='editar',
        id_usuario=id_usuario,
        dados=dados,
        perfis=perfis,
        ufs=UFS,
    )


@app.route('/usuarios/<int:id_usuario>/excluir', methods=['POST'])
def excluir_usuario(id_usuario):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    if id_usuario == session['id_usuario']:
        flash('Você não pode excluir o seu próprio usuário.', 'danger')
        return redirect(url_for('listar_usuarios'))

    usuario = execute_one(
        'SELECT id_usuario, nome FROM usuarios WHERE id_usuario = %s',
        (id_usuario,),
    )
    if usuario is None:
        abort(404)

    execute_query('DELETE FROM usuarios WHERE id_usuario = %s', (id_usuario,))
    flash(f'Usuário "{usuario["nome"]}" excluído.', 'success')
    return redirect(url_for('listar_usuarios'))


# ==============================================================================
# PLATAFORMAS
# ==============================================================================

@app.route('/plataformas')
def listar_plataformas():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    plataformas = execute_query(
        'SELECT id_plataforma, nome, fabricante, tipo, data_lancamento, criado_em '
        'FROM plataformas ORDER BY nome',
        fetch=True,
    )
    return render_template(
        'plataformas/lista-plataformas.html', titulo='Plataformas', plataformas=plataformas
    )


@app.route('/plataformas/inserir', methods=['GET', 'POST'])
def inserir_plataforma():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    dados = {}

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'fabricante': request.form.get('fabricante', '').strip(),
            'tipo': request.form.get('tipo', ''),
            'data_lancamento': request.form.get('data_lancamento', '').strip() or None,
        }
        erros = validar_plataforma(dados)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                novo_id = execute_insert(
                    'INSERT INTO plataformas (nome, fabricante, tipo, data_lancamento) '
                    'VALUES (%s, %s, %s, %s)',
                    (dados['nome'], dados['fabricante'], dados['tipo'], dados['data_lancamento']),
                )
                flash(f'Plataforma "{dados["nome"]}" cadastrada (código {novo_id}).', 'success')
                return redirect(url_for('listar_plataformas'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe uma plataforma com este nome.', 'danger')
                else:
                    raise

    return render_template(
        'plataformas/cadastro-plataformas.html',
        acao='criar',
        id_plataforma=None,
        dados=dados,
        tipos=TIPOS_PLATAFORMA,
    )


@app.route('/plataformas/<int:id_plataforma>/editar', methods=['GET', 'POST'])
def editar_plataforma(id_plataforma):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    plataforma = execute_one(
        'SELECT id_plataforma, nome, fabricante, tipo, data_lancamento '
        'FROM plataformas WHERE id_plataforma = %s',
        (id_plataforma,),
    )
    if plataforma is None:
        abort(404)

    dados = plataforma

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'fabricante': request.form.get('fabricante', '').strip(),
            'tipo': request.form.get('tipo', ''),
            'data_lancamento': request.form.get('data_lancamento', '').strip() or None,
        }
        erros = validar_plataforma(dados, id_plataforma)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            try:
                execute_query(
                    'UPDATE plataformas SET nome = %s, fabricante = %s, tipo = %s, data_lancamento = %s '
                    'WHERE id_plataforma = %s',
                    (
                        dados['nome'],
                        dados['fabricante'],
                        dados['tipo'],
                        dados['data_lancamento'],
                        id_plataforma,
                    ),
                )
                flash(f'Plataforma "{dados["nome"]}" atualizada.', 'success')
                return redirect(url_for('listar_plataformas'))
            except Error as erro:
                if erro.errno == 1062:
                    flash('Já existe uma plataforma com este nome.', 'danger')
                else:
                    raise

    return render_template(
        'plataformas/cadastro-plataformas.html',
        acao='editar',
        id_plataforma=id_plataforma,
        dados=dados,
        tipos=TIPOS_PLATAFORMA,
    )


@app.route('/plataformas/<int:id_plataforma>/excluir', methods=['POST'])
def excluir_plataforma(id_plataforma):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    plataforma = execute_one(
        'SELECT id_plataforma, nome FROM plataformas WHERE id_plataforma = %s',
        (id_plataforma,),
    )
    if plataforma is None:
        abort(404)

    jogos = execute_one(
        'SELECT COUNT(*) AS total FROM jogos WHERE plataforma_id = %s',
        (id_plataforma,),
    )
    if jogos['total'] > 0:
        flash(
            f'A plataforma "{plataforma["nome"]}" tem {jogos["total"]} jogo(s) e não pode ser excluída.',
            'danger',
        )
        return redirect(url_for('listar_plataformas'))

    try:
        execute_query('DELETE FROM plataformas WHERE id_plataforma = %s', (id_plataforma,))
        flash(f'Plataforma "{plataforma["nome"]}" excluída.', 'success')
    except Error as erro:
        if erro.errno == 1451:
            flash('Esta plataforma está em uso e não pode ser excluída.', 'danger')
        else:
            raise

    return redirect(url_for('listar_plataformas'))


# ==============================================================================
# JOGOS
# ==============================================================================

@app.route('/jogos')
def listar_jogos():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    jogos = execute_query(SELECT_JOGO + ' ORDER BY j.nome', fetch=True)
    return render_template('jogos/lista-jogos.html', titulo='Jogos', jogos=jogos)


@app.route('/jogos/inserir', methods=['GET', 'POST'])
def inserir_jogo():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    dados = {'estoque': 0, 'ativo': 1}

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'genero': request.form.get('genero', '') or None,
            'plataforma_id': request.form.get('plataforma_id', ''),
            'preco': request.form.get('preco', '').strip(),
            'estoque': request.form.get('estoque', '').strip(),
            'data_lancamento': request.form.get('data_lancamento', '').strip() or None,
        }
        dados['ativo'] = 1 if request.form.get('ativo') == '1' else 0

        capa = request.files.get('capa')
        if capa is not None and capa.filename == '':
            capa = None

        erros = validar_jogo(dados, capa)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            caminho_capa = salvar_capa(capa) if capa is not None else None
            novo_id = execute_insert(
                'INSERT INTO jogos (nome, genero, plataforma_id, preco, estoque, data_lancamento, capa, ativo) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                (
                    dados['nome'],
                    dados['genero'],
                    dados['plataforma_id'],
                    converter_preco(dados['preco']),
                    int(dados['estoque']),
                    dados['data_lancamento'],
                    caminho_capa,
                    dados['ativo'],
                ),
            )
            flash(f'Jogo "{dados["nome"]}" cadastrado (código {novo_id}).', 'success')
            return redirect(url_for('listar_jogos'))

    plataformas = execute_query('SELECT id_plataforma, nome FROM plataformas ORDER BY nome', fetch=True)
    return render_template(
        'jogos/cadastro-jogos.html',
        acao='criar',
        id_jogo=None,
        dados=dados,
        generos=GENEROS,
        plataformas=plataformas,
        capa_atual=None,
    )


@app.route('/jogos/<int:id_jogo>/editar', methods=['GET', 'POST'])
def editar_jogo(id_jogo):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    jogo = execute_one(SELECT_JOGO + ' WHERE j.id_jogo = %s', (id_jogo,))
    if jogo is None:
        abort(404)

    dados = jogo.copy()
    dados['preco'] = formatar_numero(jogo['preco'])

    if request.method == 'POST':
        dados = {
            'nome': request.form.get('nome', '').strip(),
            'genero': request.form.get('genero', '') or None,
            'plataforma_id': request.form.get('plataforma_id', ''),
            'preco': request.form.get('preco', '').strip(),
            'estoque': request.form.get('estoque', '').strip(),
            'data_lancamento': request.form.get('data_lancamento', '').strip() or None,
        }
        dados['ativo'] = 1 if request.form.get('ativo') == '1' else 0

        capa = request.files.get('capa')
        if capa is not None and capa.filename == '':
            capa = None

        erros = validar_jogo(dados, capa)
        if erros:
            for mensagem in erros:
                flash(mensagem, 'danger')
        else:
            sql = (
                'UPDATE jogos SET nome = %s, genero = %s, plataforma_id = %s, preco = %s, '
                'estoque = %s, data_lancamento = %s, ativo = %s'
            )
            params = [
                dados['nome'],
                dados['genero'],
                dados['plataforma_id'],
                converter_preco(dados['preco']),
                int(dados['estoque']),
                dados['data_lancamento'],
                dados['ativo'],
            ]

            nova_capa = None
            remover_capa = request.form.get('remover_capa') == '1'
            if capa is not None:
                nova_capa = salvar_capa(capa)
                sql += ', capa = %s'
                params.append(nova_capa)
            elif remover_capa:
                sql += ', capa = %s'
                params.append(None)

            sql += ' WHERE id_jogo = %s'
            params.append(id_jogo)

            execute_query(sql, tuple(params))

            if nova_capa is not None or remover_capa:
                apagar_capa(jogo['capa'])

            flash(f'Jogo "{dados["nome"]}" atualizado.', 'success')
            return redirect(url_for('listar_jogos'))

    plataformas = execute_query('SELECT id_plataforma, nome FROM plataformas ORDER BY nome', fetch=True)
    return render_template(
        'jogos/cadastro-jogos.html',
        acao='editar',
        id_jogo=id_jogo,
        dados=dados,
        generos=GENEROS,
        plataformas=plataformas,
        capa_atual=jogo['capa'],
    )


@app.route('/jogos/<int:id_jogo>/excluir', methods=['POST'])
def excluir_jogo(id_jogo):
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    jogo = execute_one(
        'SELECT id_jogo, nome, capa FROM jogos WHERE id_jogo = %s',
        (id_jogo,),
    )
    if jogo is None:
        abort(404)

    execute_query('DELETE FROM jogos WHERE id_jogo = %s', (id_jogo,))
    apagar_capa(jogo['capa'])
    flash(f'Jogo "{jogo["nome"]}" excluído.', 'success')
    return redirect(url_for('listar_jogos'))


# ==============================================================================
# RELATÓRIOS
# ==============================================================================

@app.route('/relatorios')
def relatorios():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    return render_template('relatorios/relatorios.html', titulo='Relatórios gerenciais')


@app.route('/relatorios/usuarios')
def relatorio_usuarios():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    por_perfil = execute_query(
        'SELECT p.nome AS perfil, COUNT(u.id_usuario) AS total '
        'FROM perfis p '
        'LEFT JOIN usuarios u ON u.perfil_id = p.id_perfil '
        'GROUP BY p.id_perfil, p.nome '
        'ORDER BY total DESC, p.nome',
        fetch=True,
    )

    por_estado = execute_query(
        'SELECT estado, COUNT(*) AS total FROM usuarios '
        'GROUP BY estado ORDER BY total DESC, estado',
        fetch=True,
    )

    por_mes = execute_query(
        "SELECT DATE_FORMAT(criado_em, '%Y-%m') AS mes, COUNT(*) AS total "
        'FROM usuarios GROUP BY mes ORDER BY mes',
        fetch=True,
    )

    return render_template(
        'relatorios/relatorio-usuarios.html',
        titulo='Relatório de usuários',
        por_perfil=por_perfil,
        por_estado=por_estado,
        por_mes=por_mes,
    )


@app.route('/relatorios/jogos')
def relatorio_jogos():
    if 'id_usuario' not in session:
        flash('Entre para continuar.', 'warning')
        return redirect(url_for('login'))

    contagem = execute_one(
        'SELECT COUNT(*) AS cadastrados, SUM(ativo = 1) AS ativos FROM jogos'
    )

    resumo = execute_one(
        'SELECT COALESCE(SUM(estoque), 0) AS unidades, '
        'COALESCE(SUM(preco * estoque), 0) AS valor_estoque, '
        'COALESCE(ROUND(AVG(preco), 2), 0) AS preco_medio '
        'FROM jogos WHERE ativo = 1'
    )

    por_genero = execute_query(
        'SELECT genero, COUNT(*) AS jogos, SUM(estoque) AS unidades, '
        'SUM(preco * estoque) AS valor, ROUND(AVG(preco), 2) AS preco_medio '
        'FROM jogos WHERE ativo = 1 '
        'GROUP BY genero ORDER BY valor DESC',
        fetch=True,
    )

    por_plataforma = execute_query(
        'SELECT p.nome AS plataforma, COUNT(j.id_jogo) AS jogos, '
        'COALESCE(SUM(j.estoque), 0) AS unidades '
        'FROM plataformas p '
        'LEFT JOIN jogos j ON j.plataforma_id = p.id_plataforma AND j.ativo = 1 '
        'GROUP BY p.id_plataforma, p.nome ORDER BY jogos DESC, p.nome',
        fetch=True,
    )

    estoque_baixo = execute_query(
        'SELECT j.id_jogo, j.nome, j.genero, p.nome AS plataforma, j.estoque '
        'FROM jogos j JOIN plataformas p ON p.id_plataforma = j.plataforma_id '
        'WHERE j.ativo = 1 AND j.estoque <= %s '
        'ORDER BY j.estoque, j.nome',
        (LIMITE_ESTOQUE_BAIXO,),
        fetch=True,
    )

    return render_template(
        'relatorios/relatorio-jogos.html',
        titulo='Relatório de jogos',
        contagem=contagem,
        resumo=resumo,
        por_genero=por_genero,
        por_plataforma=por_plataforma,
        estoque_baixo=estoque_baixo,
        limite=LIMITE_ESTOQUE_BAIXO,
    )


# ==============================================================================
# TELAS DE ERROS
# ==============================================================================

@app.errorhandler(404)
def pagina_nao_encontrada(erro):
    return render_template('404.html'), 404


@app.errorhandler(413)
def arquivo_grande_demais(erro):
    return render_template('413.html'), 413


@app.errorhandler(500)
def erro_no_servidor(erro):
    return render_template('500.html'), 500


if __name__ == '__main__':
    app.run(debug=True)
