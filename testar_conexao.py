from db import execute_one

try:
    resultado = execute_one('SELECT DATABASE() AS banco, NOW() AS agora')
    print('Conexão OK.')
    print('Banco:', resultado['banco'])
    print('Data/hora do servidor:', resultado['agora'])
except Exception as erro:
    print('Erro ao conectar ao banco:')
    print(erro)